# Restricted Scenic-like declarative subset (not a full Scenic program)
scene bridge_lake_demo
units meters kg seconds rad Z right
seed 42
param g = 9.81 m/s^2
new Sphere person
    radius 0.3
    position (0, 0, 0.5)
    mass 70 kg
    velocity (0, 0, 0) m/s
    friction 0.6
    restitution 0.1
new Box bridge
    half_extents (8, 1, 0.2)
    position (0, 0, 0)
    friction 0.8
    restitution 0.0
new Box lake
    half_extents (12, 6, 0.5)
    position in BoxRegion(center=(0, 0, -2), size=(24, 12, 4))
    position in sample BoxRegion(center=(0, 0, -2), size=(24, 12, 4))
    mass unknown
require person above bridge clearance 0 m
require person on top of bridge
require person outside lake
require person near bridge distance 0.5 m
require lake below bridge
