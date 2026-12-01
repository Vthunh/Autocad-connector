;;;; cc-doc.lsp — đọc bản vẽ: cc:drawing-info, cc:selection. Nạp cùng connector.lsp ở mỗi lần gọi.
;;;; Mọi danh sách trả về đều cắt ở limit kèm tổng thật: bản vẽ thật làm tràn context.

(defun cc:-take (lst n / out)
  (while (and lst (> n 0))
    (setq out (cons (car lst) out) lst (cdr lst) n (1- n)))
  (reverse out))

(defun cc:-capped (lst limit)
  (cc:obj (list (cons "total" (length lst)) (cons "items" (cc:-take lst limit)))))

(defun cc:-table (tbl fn / d out x)
  (setq d (tblnext tbl T))
  (while d
    (if (setq x (apply fn (list d))) (setq out (cons x out)))
    (setq d (tblnext tbl)))
  (reverse out))

(defun cc:-name (d) (cdr (assoc 2 d)))

(defun cc:-layer (d / c f)
  (setq c (cdr (assoc 62 d)) f (cdr (assoc 70 d)))
  (cc:obj (list (cons "name" (cdr (assoc 2 d))) (cons "color" (abs c)) (cons "linetype" (cdr (assoc 6 d)))
                (cons "on" (cc:bool (> c 0))) (cons "frozen" (cc:bool (= 1 (logand 1 f))))
                (cons "locked" (cc:bool (= 4 (logand 4 f)))))))

(defun cc:-counts (/ ss i ty p out)
  (if (setq ss (ssget "_X" '((410 . "Model"))))
    (repeat (setq i (sslength ss))
      (setq ty (cdr (assoc 0 (entget (ssname ss (setq i (1- i)))))))
      (if (setq p (assoc ty out))
        (setq out (subst (cons ty (1+ (cdr p))) p out))
        (setq out (cons (cons ty 1) out)))))
  (cc:obj out))

;;; (cc:drawing-info limit) -> object : dwgname, path, titled, modified, insunits, measurement, extmin, extmax, counts (loại→số, model space), layers/blocks/textstyles/dimstyles/layouts {total, items}
(defun cc:drawing-info (limit)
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
    (cons "layers" (cc:-capped (cc:-table "LAYER" 'cc:-layer) limit))
    (cons "blocks" (cc:-capped (cc:-table "BLOCK" '(lambda (d) (if (/= "*" (substr (cc:-name d) 1 1)) (cc:-name d)))) limit))
    (cons "textstyles" (cc:-capped (cc:-table "STYLE" '(lambda (d) (if (/= "" (cc:-name d)) (cc:-name d)))) limit))
    (cons "dimstyles" (cc:-capped (cc:-table "DIMSTYLE" 'cc:-name) limit))
    (cons "layouts" (cc:-capped (layoutlist) limit)))))

;;; ---------- selection ----------

(defun cc:-bbox (e / mn mx)
  (if (not (vl-catch-all-error-p
             (vl-catch-all-apply 'vla-GetBoundingBox (list (vlax-ename->vla-object e) 'mn 'mx))))
    (list (vlax-safearray->list mn) (vlax-safearray->list mx)))) ; XLINE/RAY không có bbox → nil

(defun cc:-attribs (e / n d out)
  (setq n (entnext e))
  (while (and n (= "ATTRIB" (cdr (assoc 0 (setq d (entget n))))))
    (setq out (cons (cons (cdr (assoc 2 d)) (cdr (assoc 1 d))) out) n (entnext n)))
  (cc:obj (reverse out)))

(defun cc:-ent-info (e / d ty c o)
  (setq d (entget e) ty (cdr (assoc 0 d)) c (cdr (assoc 62 d)))
  (cc:obj (append
    (list (cons "type" ty) (cons "handle" (cdr (assoc 5 d))) (cons "layer" (cdr (assoc 8 d)))
          (cons "color" (if (and c (/= c 256)) c "BYLAYER")) (cons "bbox" (cc:-bbox e)))
    (cond
      ((member ty '("TEXT" "MTEXT")) ; MTEXT dài: các nhóm 3 rồi nhóm 1
       (list (cons "text" (apply 'strcat (mapcar 'cdr (vl-remove-if-not '(lambda (p) (member (car p) '(1 3))) d))))))
      ((= ty "INSERT")
       (list (cons "block" (cdr (assoc 2 d))) (cons "attributes" (if (= 1 (cdr (assoc 66 d))) (cc:-attribs e)))))
      ((= ty "DIMENSION") (list (cons "measurement" (cdr (assoc 42 d)))))
      ((= ty "LWPOLYLINE")
       (setq o (vlax-ename->vla-object e))
       (list (cons "closed" (cc:bool (= 1 (logand 1 (cdr (assoc 70 d))))))
             (cons "length" (vla-get-Length o)) (cons "area" (vla-get-Area o))))))))

;;; (cc:selection limit) -> object : {total, items} các đối tượng chủ đang chọn — type, handle, layer, color, bbox; thêm text / block+attributes / measurement / closed+length+area tuỳ loại
(defun cc:selection (limit / ss n i out)
  (setq ss (ssget "_I") n (if ss (sslength ss) 0) i 0)
  (while (< i (min n limit))
    (setq out (cons (cc:-ent-info (ssname ss i)) out) i (1+ i)))
  (cc:obj (list (cons "total" n) (cons "items" (reverse out)))))

(princ)
