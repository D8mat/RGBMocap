# Upstream integration 2026-12-02

Integrated 184280981c45..cbc985ff8a588 (eight commits): optional Original FPS, timestamp-aware source trim/shared camera clock, video-track end and source audio timing, GEM-X endpoint tolerance, and SAM 3.1 VRAM reductions.

Preserved integrated PEAR, custom retargeting/exports, material and texture preview, multi-viewport/camera preview, Unity/3ds Max/Unreal streaming and five-minute durations. Seven-field fork actor records remain supported across streaming targets. Multiple-camera preview export uses the rational Original FPS encoder timing; all auxiliary MAMMA views now use the same source-offset resolver as the primary camera. Original FPS is upstream-supported for ExMR/FlowHMR (up to 120 fps) and PromptHMR (up to 60 fps); MAMMA retains 30 fps.

Validation: 161 upstream tests with fork-aware PEAR/export expectations: 160 passed, one PEAR-removal-only test intentionally skipped. Additional offscreen GUI, seven-field source publication for all four targets, rational FPS, duration boundaries, and camera composition checks passed. Model files were read from the installed environment for inventory checks; no full AI reconstruction or five-minute high-FPS inference was run. SAM changes retain our bounded decoded-video cache; segmented/resumable tracking remains excluded as requested.

Origin remains D8mat/RGBMocap. No models or user projects are migrated. Existing external Unreal projects and receiver plugin copies are not overwritten.

Deployment validation: the same 161-test suite against the main installation passed (160 passed; PEAR removal intentionally skipped). The UE 5.7 sender was rebuilt and the real local provider startup handshake passed. Source backup and prior bridge receipt: D:\_install\mocap_AI\upstream_20261202\backup-20261202-093436. No commit or push performed.
