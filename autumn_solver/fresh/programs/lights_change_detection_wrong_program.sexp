(program
  (= GRID_SIZE 16)
  
  (object Light (: turnedOn Bool) (Cell 0 0 (if turnedOn then "yellow" else "white")))
  
  (: lights (List Light))
  (= lights (initnext (map (--> pos (Light false pos)) (filter (--> pos (== (.. pos x) (.. pos y))) (allPositions GRID_SIZE))) 
                      (prev lights)))
  
  (: cntz Number) (= cntz (initnext 0 (prev cntz))) (on (& clicked (< cntz 5))  (= lights (updateObj lights (--> obj (updateObj obj "turnedOn" (! (.. obj turnedOn))))))) (on clicked (= cntz (+ (prev cntz) 1)))
  )