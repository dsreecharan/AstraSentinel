# Model-only console controls

The separate CLASSES selector has been removed from flight_console.py.
Standard COCO checkpoints now use all their COCO categories by default.
The local trained.pt and Open Images V7 weights retain their model-specific
general-object validation and filtering. No unknown classes are relabeled
or enabled. An incompatible trained.pt still fails validation.
Experimental World and combined traffic/hazards remain available through
MODEL; the combined option uses YOLO11s as its primary model.
Internal profiles remain necessary for correct inference and reporting.

Run: .venv\Scripts\python.exe -m unittest test_console_model_options test_integrated_console test_perception_profiles -v
