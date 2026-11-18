# Data files

Put your two CSVs here (or change the paths in `workout_recommender/config.py`):

| File | Used for | Required columns |
|------|----------|------------------|
| `gym_members_exercise_tracking.csv` | calorie model + signal check | Age, Gender, Weight (kg), Height (m), Experience_Level, Workout_Frequency (days/week), Session_Duration (hours), Calories_Burned, Workout_Type |
| `megaGymDataset.csv` | exercise selection | Title, Type, BodyPart, Equipment, Level (Rating is optional) |

If your column names differ, edit the constants in `config.py`.
