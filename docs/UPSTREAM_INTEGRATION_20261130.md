# Upstream integration 2026-11-30

Integrated a7fde78..184280981c45d95b0a0c7d0f6878613e582e4932. Origin remains D8mat/RGBMocap.
Integrated Body Contact correction/editable tracks, manual camera alignment including shared scenes, first-person ViDiHand2, optional FastCam/GeoCalib PromptHMR camera settings, Unreal bake and MetaHuman receiver changes, clavicle/PMX/airborne retarget and export grounding fixes, SimpleVO fallback and fixed settings job controls.

PEAR removal (174fe46) intentionally not applied per user request. Integrated PEAR, geometry, runtime, setup, CLI and Model Manager remain. New shared camera alignment entry points coexist with existing PEAR support. Optional new runtimes/models are not downloaded by this integration.
Preserved local MAMMA person-selection changes, 5000-frame limits, custom retarget/grounding/placement, custom Unreal/Blender exports, Puppet/Manny/Quinn imports, Unity/Max streaming, Track Face preview, camera video planes, orthographic and multiple viewports, material/playblast controls and collapsible panels.

Stage verification: 145 tests run, 144 passed, one native-correction test skipped because the stage does not contain the compiled runtime. Six MAMMA selection tests passed. Custom offscreen GUI/model switching, PEAR, ViDiHand2, Max target, expandable sidebar and export options passed. No full AI reconstruction or receiving Unreal editor bake was tested. New optional model performance claims remain upstream measurements.

Deployment validation: all 145 tests passed against the main installation, including native correction. Custom GUI/export/plugin checks and source composition checks passed. UE 5.7 sender was rebuilt from the updated source and its real provider handshake passed. Existing Unreal projects/receiver plugins were not overwritten; the new editor bake feature requires the updated RGBMoCapMetaHuman receiver in the target project.

Backup: D:/_install/mocap_AI/deployment_backups/20261130-094439-before-upstream-1842809. Its unreal-bridge-before.json preserves the previous sender configuration; the old versioned sender directory remains installed. No Git commit or push was performed.

Follow-up: corrected Unreal streaming bake-source unpacking for the fork seven-field actor records. Single-actor and shared-scene regression checks passed. User confirmed live streaming works in UE 5.7 after deployment.
