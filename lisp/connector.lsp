;;;; connector.lsp — lõi Autocad-connector. Thư mục lisp/ là Trusted Location của chủ.
;;;; acad_bridge.boot_command nạp lại file này ở MỌI lần gọi, rồi gọi (cc:run "<base>").
;;;; Mọi tên định nghĩa có tiền tố cc:. Chỉ dùng hàm có trên cả AutoCAD LT lẫn full.
;;;; Dòng ";;; (cc:..." là tài liệu API công khai: MCP server đưa nguyên văn vào mô tả run_lisp.

(vl-load-com)
(setq cc:*protocol* 1)
(setq cc:*version* "0.1.0") ; số phiên bản một nguồn; agent không tự tăng

;;; ---------- JSON ----------

(defun cc:-hex2 (n / d)
  (setq d "0123456789abcdef")
  (strcat (substr d (1+ (/ n 16)) 1) (substr d (1+ (rem n 16)) 1)))

(defun cc:-esc (s)
  (vl-list->string
    (apply 'append
      (mapcar
        '(lambda (c)
           (cond ((= c 34) '(92 34))
                 ((= c 92) '(92 92))
                 ((= c 10) '(92 110))
                 ((= c 13) '(92 114))
                 ((= c 9) '(92 116))
                 ((< c 32) (vl-string->list (strcat "\\u00" (cc:-hex2 c))))
                 (T (list c))))
        (vl-string->list s)))))

(defun cc:-str (s) (strcat "\"" (cc:-esc s) "\""))

(defun cc:-real (x / s)
  (setq s (rtos x 2 8)) ; DIMZIN có thể bỏ số 0 đầu (".5"): sửa lại cho đúng JSON
  (cond ((= (substr s 1 1) ".") (strcat "0" s))
        ((wcmatch s "-.*") (strcat "-0" (substr s 2)))
        (T s)))

(defun cc:-join (lst) ; một lần strcat thay vì nối dần (O(n²))
  (if lst (apply 'strcat (cdr (apply 'append (mapcar '(lambda (e) (list "," e)) lst)))) ""))

;;; (cc:obj alist) -> object : (cc:obj (list (cons "k" v) ...)) ra JSON object {"k": v}; MỌI list khác ra mảng
;; Đánh dấu rõ thay vì đoán: đoán «mọi phần tử mở đầu bằng chuỗi = object» từng nuốt mất dữ liệu (khoá trùng).
(defun cc:obj (alist) (cons 'cc:-obj alist))

(defun cc:-key (k) (cc:-str (if (= (type k) 'STR) k (vl-princ-to-string k))))

;;; (cc:bool x) -> T | :vlax-false : giá trị đúng/sai ra JSON true/false (nil thì ra null)
(defun cc:bool (x) (if x T :vlax-false))

;;; (cc:json x) -> string : giá trị LISP thành JSON. nil→null, T→true, (cc:obj ...)→object, list và cặp chấm→mảng, ename/vla-object→handle
(defun cc:json (x / ty h)
  (setq ty (type x))
  (cond
    ((null x) "null")
    ((= x T) "true")
    ((= x :vlax-false) "false")
    ((= ty 'INT) (itoa x))
    ((= ty 'REAL) (cc:-real x))
    ((= ty 'STR) (cc:-str x))
    ((= ty 'ENAME) (if (setq h (cdr (assoc 5 (entget x)))) (cc:-str h) "null"))
    ((= ty 'PICKSET) (strcat "{\"selection_count\":" (itoa (sslength x)) "}"))
    ((= ty 'VLA-OBJECT) ; Application, Document... không có Handle
     (cc:-str (if (vl-catch-all-error-p (setq h (vl-catch-all-apply 'vla-get-Handle (list x))))
                (vl-princ-to-string x)
                h)))
    ((= ty 'LIST)
     (cond
       ((eq (car x) 'cc:-obj)
        (strcat "{" (cc:-join (mapcar '(lambda (e) (strcat (cc:-key (car e)) ":" (cc:json (cdr e)))) (cdr x))) "}"))
       ((not (vl-list-length x)) (strcat "[" (cc:json (car x)) "," (cc:json (cdr x)) "]")) ; cặp chấm
       (T (strcat "[" (cc:-join (mapcar 'cc:json x)) "]"))))
    (T (cc:-str (vl-princ-to-string x)))))

;;; ---------- đọc file như dữ liệu (không qua SECURELOAD, xem spec Areas #2) ----------

(defun cc:-fail (msg) (setq cc:*fail* msg) (exit)) ; *error* của cc:run thay "quit / exit abort" bằng msg

;; Mốc cuối 'cc:-eof: thừa ")" làm `read` dừng sớm và bỏ im lặng phần code sau — mốc không còn
;; ở cuối thì báo lỗi thay vì chạy nửa chương trình rồi báo ok.
(defun cc:-read-file (path / f line s form)
  (if (not (setq f (open path "r" "utf8")))
    (cc:-fail (strcat "Không mở được " path)))
  (setq s "")
  (while (setq line (read-line f)) (setq s (strcat s line "\n")))
  (close f)
  (setq form (read (strcat "(progn\n" s "\n'cc:-eof)")))
  (if (not (equal (last form) '(quote cc:-eof)))
    (cc:-fail "Thừa dấu ) trong code: phần sau dấu ) thừa sẽ bị bỏ, không chạy gì"))
  (reverse (cdr (reverse form))))

;;; (cc:load path) -> T : nạp file .lsp UTF-8 (vd. thư viện của skill công ty) mà không bị SECURELOAD chặn
(defun cc:load (path) (eval (cc:-read-file path)) T)

;;; (cc:log x) -> x : thêm x vào mảng "logs" của kết quả (như console.log)
(defun cc:log (x) (setq cc:*logs* (cons x cc:*logs*)) x)

;;; (cc:hello) -> object : protocol, version, product, acadver, program, dwgname, dwgprefix, insunits, measurement
(defun cc:hello ()
  (cc:obj
    (list (cons "protocol" cc:*protocol*) (cons "version" cc:*version*)
          (cons "product" (getvar "PRODUCT")) (cons "acadver" (getvar "ACADVER"))
          (cons "program" (getvar "PROGRAM")) (cons "dwgname" (getvar "DWGNAME"))
          (cons "dwgprefix" (getvar "DWGPREFIX")) (cons "insunits" (getvar "INSUNITS"))
          (cons "measurement" (getvar "MEASUREMENT")))))

;;; ---------- chạy job ----------

(defun cc:-reply (base fields / tmp out f head txt)
  (setq tmp (strcat base ".json.tmp") out (strcat base ".json")
        head (list (cons "id" (vl-filename-base base)) (cons "protocol" cc:*protocol*)
                   (cons "version" cc:*version*) (cons "product" (getvar "PRODUCT"))
                   (cons "dwgname" (getvar "DWGNAME"))))
  ;; dựng JSON trước khi mở file: cc:json lỗi thì vẫn trả lời được, không để Python chờ tới TIMEOUT
  (if (vl-catch-all-error-p (setq txt (vl-catch-all-apply 'cc:json (list (cc:obj (append head fields))))))
    (setq txt (cc:json (cc:obj (append head (list (cons "ok" nil)
                                                  (cc:-err "BAD_RESULT" (strcat "Không chuyển được kết quả sang JSON: "
                                                                                (vl-catch-all-error-message txt)))))))))
  (setq f (open tmp "w" "utf8"))
  (write-line txt f)
  (close f)
  (if (findfile out) (vl-file-delete out))
  (vl-file-rename tmp out)) ; Python chỉ thấy file .json khi đã ghi xong

(defun cc:-err (code msg) (cons "error" (cc:obj (list (cons "code" code) (cons "message" msg)))))

(defun cc:-error-reply (base code msg)
  (cc:-reply base (list (cons "ok" nil) (cc:-err code msg))))

;; *error* thay vl-catch-all-apply: sau (command ...) vl-catch-all-apply nuốt lỗi (đo M6c)
;; Không đổi sysvar nào (CMDECHO...) quanh nhóm undo: setvar ngoài nhóm thành bản ghi undo riêng,
;; một U của chủ khi đó chỉ lùi setvar chứ không lùi việc job vẽ.
(defun cc:-on-error (msg)
  (if cc:*undo*
    (progn
      (vla-EndUndoMark cc:*doc*)
      (command-s "_.U"))) ; lùi đúng nhóm undo của job; nhóm rỗng không đụng việc trước của chủ (đo M6a)
  (setq *error* cc:*old-error*)
  (vl-file-delete (strcat cc:*base* ".run"))
  (cc:-error-reply cc:*base* "LISP_ERROR" (if cc:*fail* cc:*fail* msg))
  (princ))

;; undo nil: job chỉ đọc, không mở nhóm undo — nhóm rỗng vẫn được ghi, U của chủ sẽ lùi nó
;; thay vì lùi việc Claude vẽ trước đó.
;; Nhận job bằng đổi tên .lsp → .run (nguyên tử): Python huỷ bằng đổi tên .lsp → .cancelled, nên
;; đúng một bên thắng — job đã huỷ không bao giờ chạy, job đã nhận thì Python biết là đã nhận.
(defun cc:run (base undo / val)
  (cond
    ((not (vl-file-rename (strcat base ".lsp") (strcat base ".run"))) nil) ; Python đã huỷ job
    ((/= 0 (getvar "CMDACTIVE"))
     (vl-file-delete (strcat base ".run"))
     (cc:-error-reply base "BUSY_COMMAND"
       (strcat "AutoCAD đang chạy lệnh " (getvar "CMDNAMES") "; chờ chủ kết thúc lệnh rồi gọi lại")))
    ;; UNDO tắt (bit 1) hoặc chỉ một bước (bit 2): không có nhóm undo, một U không lùi trọn được và
    ;; _.U khi lỗi sẽ lùi mất thao tác của chủ → không vẽ. Job chỉ đọc vẫn chạy.
    ((and undo (or (= 0 (logand 1 (getvar "UNDOCTL"))) (/= 0 (logand 2 (getvar "UNDOCTL")))))
     (vl-file-delete (strcat base ".run"))
     (cc:-error-reply base "UNDO_OFF"
       "UNDO đang tắt hoặc chỉ một bước: một U không lùi trọn được việc vẽ. Chủ bật lại bằng UNDO > Control > All"))
    (T
     (setq cc:*base* base cc:*undo* undo cc:*logs* nil cc:*fail* nil
           cc:*doc* (vla-get-ActiveDocument (vlax-get-acad-object))
           cc:*old-error* *error*
           *error* cc:-on-error)
     (if undo (vla-StartUndoMark cc:*doc*))
     (setq cc:*t0* (getvar "MILLISECS"))
     (setq val (cc:-read-file (strcat base ".run")))
     (vl-file-delete (strcat base ".run"))
     (setq val (eval val))
     (if undo (vla-EndUndoMark cc:*doc*))
     (setq *error* cc:*old-error*)
     (cc:-reply base (list (cons "ok" T) (cons "ms" (- (getvar "MILLISECS") cc:*t0*))
                           (cons "logs" (reverse cc:*logs*)) (cons "result" val)))))
  (princ))

(princ) ; load trả về không gì: gõ ở dấu nhắc của lệnh đang chạy không thành input
