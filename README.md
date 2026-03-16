# Canvas Course Creator

A Flask + Alembic tool for provisioning Canvas LMS courses end-to-end.

## Features

- Select a Canvas instance (multiple supported)
- Sub-accounts and Enrolment Terms fetched live from Canvas
- End date auto-calculated from course type (e.g. SE Full Time = 32 weeks)
- Blueprint association + migration triggered automatically
- POD LEAD section created in every new course
- Staff Pod Lead enrolled into POD LEAD section
- Full audit log of all created courses

## Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Initialise Alembic migrations
flask --app run db init
flask --app run db migrate -m "initial"
flask --app run db upgrade

# 3. Seed sample data (edit seed.py with your real Canvas IDs/tokens first)
python seed.py

# 4. Run
python run.py
```

Visit http://localhost:5000

## Configuration

Set environment variables (or use a `.env` file):

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | `dev-secret-…` | Flask secret key |
| `DATABASE_URL` | `sqlite:///canvas_courses.db` | SQLAlchemy DB URL |

## Workflow

1. **Admin** → Add Canvas instance(s), course types (with blueprint IDs), and staff
2. **New Course** → Select instance → sub-accounts & terms load from Canvas
3. Fill in course name, reference code, course type, start date
4. Select Pod Lead (optional)
5. Submit → course is created, section added, blueprint synced, Pod Lead enrolled
6. **Success page** shows Canvas Course ID + Reference Code (click to copy)

## Course Types pre-seeded

| Name | Weeks |
|---|---|
| Software Engineering Full Time | 32 |
| Software Engineering Part Time | 42 |

Add more via Admin or directly in seed.py.

## Canvas API calls made (in order)

1. `POST /accounts/:sub_account/courses` — create course
2. `POST /courses/:id/sections` — create POD LEAD section
3. `PUT /courses/:blueprint/blueprint_templates/default/associated_courses` — link blueprint
4. `POST /courses/:blueprint/blueprint_templates/default/migrations` — push content
5. `PUT /courses/:id` — re-confirm start/end dates
6. `POST /courses/:id/enrollments` — enrol Pod Lead (if selected)
