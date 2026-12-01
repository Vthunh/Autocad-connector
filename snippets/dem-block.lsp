;; Đếm block reference theo tên trong model space (tên hiệu lực: block động không ra *U..).
;; args: (("prefix" . "D-")) lọc tên bắt đầu bằng prefix, bỏ trống = tất cả. Trả tối đa 50 tên.
(setq cc-pre (cdr (assoc "prefix" args)) cc-out nil cc-refs 0)
(if (setq cc-ss (ssget "_X" '((0 . "INSERT") (410 . "Model"))))
  (repeat (setq cc-i (sslength cc-ss))
    (setq cc-n (vla-get-EffectiveName (vlax-ename->vla-object (ssname cc-ss (setq cc-i (1- cc-i))))))
    (if (or (not cc-pre) (= cc-pre (substr cc-n 1 (strlen cc-pre))))
      (setq cc-refs (1+ cc-refs)
            cc-out (if (setq cc-p (assoc cc-n cc-out))
                     (subst (cons cc-n (1+ (cdr cc-p))) cc-p cc-out)
                     (cons (cons cc-n 1) cc-out))))))
(list (cons "names" (length cc-out)) (cons "refs" cc-refs) (cons "blocks" (cc:-take cc-out 50)))
