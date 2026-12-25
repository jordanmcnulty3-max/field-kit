# Tactical clean-up rulings (map, markers, tracks, routes)

Takes the items `docs/v7.8-rulings.md` and the backlog listed as left as found. Tests: `tests/test_tactical_cleanup.py`.

## Decisions, each with its cost if wrong

- **A lone wild GPS fix is not recorded in a track.** A fix the phone could not have reached at 12 m/s, past what the two accuracies explain, waits for the next fix: nearer the held one, both are recorded (a car); otherwise the held one is dropped. Cost: two wild fixes in a row still get through; stopping a recording at speed can lose the last fix. Simulated for 20 minutes at 0 to 30 m/s and 5 to 45 m accuracy: with no wild fixes the tracks are the same up to 20 m accuracy; with 1 in 100 wild, a 1.4 m/s walk at 5 m accuracy reads 1.9 km instead of 9.1 km (true 1.7 km). Not walked with a real phone.
- **Go to grid reads short grids** (`123 678`, `12345 67890`, `VN 123 678`) as the nearest match to the crosshair, and shows the full grid it went to. Zoomed out past zoom 8 it uses the phone's position instead, and with none it asks for more. Cost: more than about 50 km from the place meant, digits alone land in the wrong 100 km square; the message shows it. Three digits a side with no letters is now a grid, not whole degrees. The Position screen's Add still needs the full grid, because it makes a marker at once.
- **Walk this route starts at the point nearest a live position** and says so. Point 1 when there is no live position, within 50 m of point 1, or when the nearest is the last point. Points within 50 m of the nearest count as equal and the earliest wins. Cost: on an out-and-back the way out is always chosen; Previous and Next correct it.
- **The markers list is not redrawn while a finger is on it.** The redraw runs 0.1 s after the finger lifts.
- **A default marker name is never one already in use.** Before, deleting WP 1 of three made the next one a second WP 3.
- **Leaving an existing marker with changes asks "Discard your changes? The marker stays as it was."** A new marker, or one a teammate deleted meanwhile, still asks "Discard this marker?".
- **An area whose outline crosses itself shows no size**, only that it crosses. An area over the date line now has the right size.
- **An incomplete saved map has a Finish button** that downloads only what is missing. Before, "Download it again" made a second entry, for whatever the map showed at the time.
- **Save as route on a track turns follow off**, so the next fix does not pan away from the route.
- **With location blocked during a recording** the pill says "Recording paused: location is blocked"; how to allow it shows once, on the map.

## Left as found

Standing still in poor accuracy can still add distance, and the 0.3 m/s and 10 minute figures stand: these need a real walk. "Arrived" does not latch. The Tools icon is still a ruler. A marker at your own position sits under the blue dot. A second quick Escape skips the discard question (the browser's limit).
