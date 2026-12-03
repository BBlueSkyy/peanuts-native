# Stable launcher extraction validation

## Independent touch controls

Restores the final generic touch-control changes from the compatibility branch
(original commits 58f64866, 8ff9ebe7, e189fb51 and c6bfb978), without its game
profiles, memory changes or diagnostics. Each control can be moved and resized;
legacy group transforms remain a baseline and settings remain per screen shape.

`python3 -m unittest dm.tools.tests.test_android_touch_layout -v`: 7 tests passed.
The JVM harness executes the production geometry, persistence, editor and input
methods with Android I/O stubs. It checks independent movement and restart
persistence, legacy transforms, rotation profiles, button and pinch bounds,
pointer IDs/cancellation, reversing a drag at the edge, malformed saved values,
visibility modes, and guest-input suppression during editing.

No physical-device run was available in this session. Rendering, haptics,
physical multi-touch, system/Turnip driver runs and Moto G100 ergonomics remain
unverified; these source-level tests do not establish a game's playability.
