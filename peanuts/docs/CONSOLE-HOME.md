# Optional console Home

Settings > App > Look > Launcher interface > Console enables a second Home presentation.
Original is the default and can also be selected directly from the Console dock.

The view draws the existing Library rows: their game icons, builds, updates and launch checks.
D-pad/focus and A open a title; Y or hold opens its existing game page/options.
Add game, Rescan, Builds and Settings lead to the ordinary app features.
The layout adapts to the current screen; it does not force an orientation.

The request's origin is propagated through MainActivity's normal checked launch, including
shader and driver dialogs, into the internal GameActivity intent. Console starts replace
StartCover's art with a black screen, Nintendo text and a locally drawn controller mark
in the corners. No central game card, progress bar or forced delay. The first-frame
detector and failure UI are the existing ones. Default Home, external launchers,
ADB and Prepare do not set this flag. The mode is not a separate game database.

Reference: https://github.com/LeoPortillaDev/QPlay (horizontal library, focus and dock),
and the owner's video. The new Java Views implementation does not copy QPlay code,
resources or official Nintendo logo files. The corner marks are text/vector approximations;
Nintendo is not affiliated with this fork. Review trademark use before public distribution.

Validation required on API 31: select Console, D-pad/touch launch, open game page,
add/rescan, cancel a launch warning, launch a prepared game with Smooth start screen on
and off, verify first-frame transition/return, switch Original and verify ordinary boot,
check missing pack, DLC/update, external shortcut and Prepare. No native backend,
profiles, signing key, package ID or storage changes.
