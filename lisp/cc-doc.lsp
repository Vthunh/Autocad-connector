;;;; cc-doc.lsp — đọc bản vẽ: cc:drawing-info, cc:selection. Nạp cùng connector.lsp ở mỗi lần gọi.
;;;; Mọi danh sách trả về đều cắt ở limit kèm tổng thật: bản vẽ thật làm tràn context.

(defun cc:-take (lst n / out)
  (while (and lst (> n 0))
    (setq out (cons (car lst) out) lst (cdr lst) n (1- n)))
  (reverse out))

(defun cc:-drop (lst n)
  (while (and lst (> n 0)) (setq lst (cdr lst) n (1- n)))
  lst)

;; total là tổng SAU lọc; offset/limit để lật trang khi bản vẽ có hàng trăm layer
(defun cc:-capped (lst limit offset)
  (cc:obj (list (cons "total" (length lst)) (cons "items" (cc:-take (cc:-drop lst offset) limit)))))

(defun cc:-match-p (name) (wcmatch (strcase name) (strcase cc:*match*))) ; cc:*match* do cc:drawing-info đặt

(defun cc:-table (tbl fn / d out x)
  (setq d (tblnext tbl T))
  (while d
    (if (setq x (apply fn (list d))) (setq out (cons x out)))
    (setq d (tblnext tbl)))
  (reverse out))

(defun cc:-name (d) (if (cc:-match-p (cdr (assoc 2 d))) (cdr (assoc 2 d))))

(defun cc:-layer (d / c f)
  (setq c (cdr (assoc 62 d)) f (cdr (assoc 70 d)))
  (if (cc:-match-p (cdr (assoc 2 d)))
    (cc:obj (list (cons "name" (cdr (assoc 2 d))) (cons "color" (abs c)) (cons "linetype" (cdr (assoc 6 d)))
                  (cons "on" (cc:bool (> c 0))) (cons "frozen" (cc:bool (= 1 (logand 1 f))))
                  (cons "locked" (cc:bool (= 4 (logand 4 f))))))))

(defun cc:-block (d) ; bỏ block ẩn danh (*U, *D…) và xref (cờ 4: đã liệt kê riêng ở xrefs)
  (if (and (/= "*" (substr (cdr (assoc 2 d)) 1 1)) (= 0 (logand 4 (cdr (assoc 70 d)))))
    (cc:-name d)))

(defun cc:-xref (d / f)
  (setq f (cdr (assoc 70 d)))
  (if (and (= 4 (logand 4 f)) (cc:-match-p (cdr (assoc 2 d))))
    (cc:obj (list (cons "name" (cdr (assoc 2 d))) (cons "path" (cdr (assoc 1 d)))
                  (cons "resolved" (cc:bool (= 32 (logand 32 f))))))))

(defun cc:-counts (/ ss i ty p out)
  (if (setq ss (ssget "_X" '((410 . "Model"))))
    (repeat (setq i (sslength ss))
      (setq ty (cdr (assoc 0 (entget (ssname ss (setq i (1- i)))))))
      (if (setq p (assoc ty out))
        (setq out (subst (cons ty (1+ (cdr p))) p out))
        (setq out (cons (cons ty 1) out)))))
  (cc:obj out))

;;; (cc:drawing-info limit offset match) -> object : dwgname, path, titled, modified, insunits, measurement, extmin, extmax, counts (loại→số, model space), layers/blocks/xrefs/textstyles/dimstyles/layouts {total, items}; match = mẫu wcmatch không phân biệt hoa thường ("*" = tất cả), total tính sau lọc
(defun cc:drawing-info (limit offset match)
  (setq cc:*match* match)
  (cc:obj (list
    (cons "dwgname" (getvar "DWGNAME"))
    (cons "path" (strcat (getvar "DWGPREFIX") (getvar "DWGNAME")))
    (cons "titled" (cc:bool (= 1 (getvar "DWGTITLED"))))
    (cons "modified" (cc:bool (/= 0 (getvar "DBMOD"))))
    (cons "insunits" (getvar "INSUNITS"))
    (cons "measurement" (getvar "MEASUREMENT"))
    (cons "extmin" (getvar "EXTMIN"))
    (cons "extmax" (getvar "EXTMAX"))
    (cons "counts" (cc:-counts))
    (cons "layers" (cc:-capped (cc:-table "LAYER" 'cc:-layer) limit offset))
    (cons "blocks" (cc:-capped (cc:-table "BLOCK" 'cc:-block) limit offset))
    (cons "xrefs" (cc:-capped (cc:-table "BLOCK" 'cc:-xref) limit offset))
    (cons "textstyles" (cc:-capped (cc:-table "STYLE" '(lambda (d) (if (/= "" (cdr (assoc 2 d))) (cc:-name d)))) limit offset))
    (cons "dimstyles" (cc:-capped (cc:-table "DIMSTYLE" 'cc:-name) limit offset))
    (cons "layouts" (cc:-capped (vl-remove-if-not 'cc:-match-p (layoutlist)) limit offset)))))

;;; ---------- chữ ----------

(defun cc:-hexval (chars / n c)
  (setq n 0)
  (foreach c chars
    (setq n (+ (* n 16) (cond ((<= 48 c 57) (- c 48)) ((<= 65 c 70) (- c 55)) ((<= 97 c 102) (- c 87)) (T 0)))))
  n)

;; Bỏ mã định dạng MTEXT. Mã có tham số (\f..; \H..; \p..; ...) bỏ tới ";"; mã lạ thì GIỮ nguyên chữ
;; (thà còn sót mã còn hơn nuốt mất nội dung).
(defun cc:-mtext-plain (s / l c n out)
  (setq l (vl-string->list s))
  (while l
    (setq c (car l) l (cdr l))
    (cond
      ((= c 92)                                         ; \
       (setq n (car l) l (cdr l))
       (cond
         ((null n) (setq out (cons 92 out)))
         ((member n '(80 78)) (setq out (cons 10 out)))  ; \P \N xuống dòng
         ((member n '(92 123 125)) (setq out (cons n out))) ; \\ \{ \}
         ((= n 126) (setq out (cons 32 out)))            ; \~ cách không ngắt
         ((member n '(76 108 79 111 75 107)) nil)        ; \L \l \O \o \K \k gạch chân/trên/ngang
         ((and (= n 85) (= (car l) 43))                  ; \U+XXXX
          (setq out (cons (cc:-hexval (cc:-take (cdr l) 4)) out) l (cdr (cdr (cdr (cdr (cdr l)))))))
         ((= n 83)                                       ; \S a^b; a/b; a#b; → a/b
          (while (and l (/= (car l) 59))
            (setq out (cons (if (member (car l) '(94 35)) 47 (car l)) out) l (cdr l)))
          (setq l (cdr l)))
         ((member n '(102 70 72 104 87 119 81 113 84 116 65 97 67 99 112)) ; \f \H \W \Q \T \A \C \p
          (while (and l (/= (car l) 59)) (setq l (cdr l)))
          (setq l (cdr l)))
         (T (setq out (cons n (cons 92 out))))))
      ((member c '(123 125)) nil)                       ; { }
      (T (setq out (cons c out)))))
  (vl-list->string (reverse out)))

(defun cc:-subst-all (old new s / i)
  (setq i 0)
  (while (setq i (vl-string-search old s i))
    (setq s (vl-string-subst new old s i) i (+ i (strlen new))))
  s)

(defun cc:-percent (s) ; mã %% của TEXT/ATTRIB
  (foreach p '(("%%c" . "Ø") ("%%C" . "Ø") ("%%d" . "°") ("%%D" . "°") ("%%p" . "±") ("%%P" . "±") ("%%%" . "%"))
    (setq s (cc:-subst-all (car p) (cdr p) s)))
  s)

;;; (cc:text ename) -> string | nil : chữ thuần ĐANG HIỂN THỊ của TEXT/MTEXT/ATTRIB/MULTILEADER/DIMENSION (bỏ mã định dạng, đủ chữ dài; dim: chữ ghi đè, nil nếu không ghi đè). Dùng thay (cdr (assoc 1 ...))
(defun cc:text (e / d ty r s)
  (setq d (entget e) ty (cdr (assoc 0 d)))
  (cond
    ((member ty '("MTEXT" "MULTILEADER")) ; vla-get-TextString: đủ chữ dài (nhóm 1 chỉ là đoạn cuối)
     (if (not (vl-catch-all-error-p
                (setq r (vl-catch-all-apply 'vla-get-TextString (list (vlax-ename->vla-object e))))))
       (cc:-mtext-plain r)))                            ; multileader chứa block → lỗi vla → nil
    ((member ty '("TEXT" "ATTRIB" "ATTDEF")) (cc:-percent (cdr (assoc 1 d))))
    ((= ty "DIMENSION")
     (setq s (cdr (assoc 1 d)))
     (if (and s (/= s "") (/= s "<>"))
       (cc:-mtext-plain (cc:-subst-all "<>" (rtos (cdr (assoc 42 d)) 2 (getvar "DIMDEC")) s))))))

;;; ---------- selection ----------

(defun cc:-bbox (e / mn mx)
  (if (not (vl-catch-all-error-p
             (vl-catch-all-apply 'vla-GetBoundingBox (list (vlax-ename->vla-object e) 'mn 'mx))))
    (list (vlax-safearray->list mn) (vlax-safearray->list mx)))) ; XLINE/RAY không có bbox → nil

(defun cc:-try (fn args / r) ; gọi vla có thể lỗi (thuộc tính không có ở bản LT/đối tượng này) → nil
  (if (not (vl-catch-all-error-p (setq r (vl-catch-all-apply fn args)))) r))

(defun cc:-val (v) ; giá trị variant của vla thành giá trị LISP đổi được sang JSON
  (if (= (type v) 'VARIANT) (setq v (vlax-variant-value v)))
  (if (= (type v) 'SAFEARRAY) (cc:-try 'vlax-safearray->list (list v)) v))

(defun cc:-attribs (e / n d out)
  (setq n (entnext e))
  (while (and n (= "ATTRIB" (cdr (assoc 0 (setq d (entget n))))))
    (setq out (cons (cons (cdr (assoc 2 d)) (cc:text n)) out) n (entnext n)))
  (cc:obj (reverse out)))

(defun cc:-dynamic (o / props out)
  (if (and (= :vlax-true (cc:-try 'vla-get-IsDynamicBlock (list o)))
           (setq props (cc:-try '(lambda () (vlax-safearray->list (vlax-variant-value (vla-GetDynamicBlockProperties o))))
                                nil)))
    (progn
      (foreach p props
        (if (/= "Origin" (vla-get-PropertyName p))
          (setq out (cons (cons (vla-get-PropertyName p) (cc:-val (cc:-try 'vla-get-Value (list p)))) out))))
      (cc:obj (reverse out)))))

;;; (cc:table ename max-rows) -> mảng các hàng, mỗi hàng là mảng chữ thuần các ô (ACAD_TABLE; ô lỗi/trống → "")
(defun cc:table (e max-rows / o rows cols r c row out)
  (setq o (vlax-ename->vla-object e) rows (vla-get-Rows o) cols (vla-get-Columns o) r 0)
  (while (< r (min rows max-rows))
    (setq c 0 row nil)
    (while (< c cols)
      (setq row (cons (cc:-mtext-plain (cond ((cc:-try 'vla-GetText (list o r c))) (""))) row) c (1+ c)))
    (setq out (cons (reverse row) out) r (1+ r)))
  (reverse out))

(defun cc:-ent-info (e / d ty c o)
  (setq d (entget e) ty (cdr (assoc 0 d)) c (cdr (assoc 62 d)) o (vlax-ename->vla-object e))
  (cc:obj (append
    (list (cons "type" ty) (cons "handle" (cdr (assoc 5 d))) (cons "layer" (cdr (assoc 8 d)))
          (cons "color" (if (and c (/= c 256)) c "BYLAYER")) (cons "bbox" (cc:-bbox e)))
    (if (member ty '("TEXT" "MTEXT" "MULTILEADER" "ATTDEF")) (list (cons "text" (cc:text e))))
    (cond
      ((= ty "INSERT") ; block động: tên thật là *U…, tên hiệu lực mới là tên người đặt
       (list (cons "block" (cond ((cc:-try 'vla-get-EffectiveName (list o))) ((cdr (assoc 2 d)))))
             (cons "name" (cdr (assoc 2 d)))
             (cons "dynamic" (cc:-dynamic o))
             (cons "attributes" (if (= 1 (cdr (assoc 66 d))) (cc:-attribs e)))))
      ((= ty "DIMENSION") ; text: chữ ghi đè đang hiển thị (null nếu hiện đúng số đo)
       (list (cons "measurement" (cdr (assoc 42 d))) (cons "text" (cc:text e))))
      ((= ty "HATCH") (list (cons "pattern" (cdr (assoc 2 d))) (cons "area" (cc:-try 'vla-get-Area (list o)))))
      ((= ty "CIRCLE") (list (cons "length" (vla-get-Circumference o)) (cons "area" (vla-get-Area o))))
      ((= ty "ARC") (list (cons "length" (vla-get-ArcLength o))))
      ((= ty "ACAD_TABLE")
       (list (cons "rows" (vla-get-Rows o)) (cons "columns" (vla-get-Columns o)) (cons "cells" (cc:table e 30))))
      ((= ty "LWPOLYLINE")
       (list (cons "closed" (cc:bool (= 1 (logand 1 (cdr (assoc 70 d))))))
             (cons "length" (vla-get-Length o)) (cons "area" (vla-get-Area o))))))))

;;; (cc:selection limit) -> object : {total, items} các đối tượng chủ đang chọn — type, handle, layer, color, bbox; thêm text (chữ thuần) / block (tên hiệu lực)+name+dynamic+attributes / measurement+text (dim) / pattern+area (hatch) / rows+columns+cells (table) / closed+length+area tuỳ loại
(defun cc:selection (limit / ss n i out)
  (setq ss (ssget "_I") n (if ss (sslength ss) 0) i 0)
  (while (< i (min n limit))
    (setq out (cons (cc:-ent-info (ssname ss i)) out) i (1+ i)))
  (cc:obj (list (cons "total" n) (cons "items" (reverse out)))))

(princ)
