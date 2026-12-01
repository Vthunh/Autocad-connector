;; Đếm block reference theo tên trong model space (tên hiệu lực: block động không ra *U..).
;; args: (("prefix" . "D-")) lọc tên bắt đầu bằng prefix (không phân biệt hoa thường), bỏ trống = tất cả. Trả tối đa 50 tên.
((lambda (/ pre out refs ss i n p) ; lambda có biến cục bộ: không rò biến toàn cục vào bản vẽ
   (setq pre (if (cdr (assoc "prefix" args)) (strcase (cdr (assoc "prefix" args)))) refs 0)
   (if (setq ss (ssget "_X" '((0 . "INSERT") (410 . "Model"))))
     (repeat (setq i (sslength ss))
       (setq n (vla-get-EffectiveName (vlax-ename->vla-object (ssname ss (setq i (1- i))))))
       (if (or (not pre) (= pre (strcase (substr n 1 (strlen pre)))))
         (setq refs (1+ refs)
               out (if (setq p (assoc n out))
                     (subst (cons n (1+ (cdr p))) p out)
                     (cons (cons n 1) out))))))
   (cc:obj (list (cons "names" (length out)) (cons "refs" refs) (cons "blocks" (cc:obj (cc:-take out 50)))))))
