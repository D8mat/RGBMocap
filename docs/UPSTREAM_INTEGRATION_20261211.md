# Upstream integration 2026-12-11

Integrated upstream 7ddc40767db3 through 6c9b89898bdc07baf827633fc3df04bb54c4546c.

Includes ranged contact corrections, Hand Floor Guard, Knee Pin, Stay In Place, GEM-X smoothing, consistent finger smoothing, PMX foot IK export, committed face capture options and character FBX shape-key baking, atomic PromptHMR publication, clickable empty video view, Windows launcher source/build support and updated guides.

Preserves integrated PEAR, Shadow theme, five-minute body-model limits, custom retargeting and exports, Unreal/Blender/Unity/3ds Max streaming, tracked face overlay, multicamera preview export and shared preview decoding. No model or project migration is performed. Optional launcher executable is built by the installation workflow; this source update does not install new runtime packages.

Validation: 273 tests, 272 passed and one legacy PEAR-removal test intentionally skipped. Fork-specific checks cover GUI controls, seven-field stream sources and rational FPS, duration boundaries, stacked camera export, four-camera preview privacy, PEAR thumbnails and independent secondary-view renderers. No full model inference or external live receiver session was run.
