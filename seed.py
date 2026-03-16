"""
seed.py — populate the database with sample data for local development.
Run once after `flask db upgrade`:
    python seed.py
"""
from run import app
from app import db
from app.models import CanvasInstance, CourseType, Staff


def seed():
    with app.app_context():
        db.create_all()

        # Canvas Instances
        if not CanvasInstance.query.first():
            db.session.add(CanvasInstance(
                name="Sandbox",
                base_url="https://yourschool.test.instructure.com",
                api_token="YOUR_SANDBOX_TOKEN_HERE",
            ))
            db.session.add(CanvasInstance(
                name="Production",
                base_url="https://yourschool.instructure.com",
                api_token="YOUR_PRODUCTION_TOKEN_HERE",
            ))

        # Course Types
        if not CourseType.query.first():
            db.session.add(CourseType(
                name="Software Engineering Full Time",
                duration_weeks=32,
                blueprint_course_id="11111",   # replace with real Canvas blueprint ID
            ))
            db.session.add(CourseType(
                name="Software Engineering Part Time",
                duration_weeks=42,
                blueprint_course_id="22222",   # replace with real Canvas blueprint ID
            ))

        # Staff
        if not Staff.query.first():
            db.session.add(Staff(
                name="Alice Johnson",
                email="alice@institution.edu",
                canvas_user_id="100001",
                role="Pod Lead",
            ))
            db.session.add(Staff(
                name="Bob Williams",
                email="bob@institution.edu",
                canvas_user_id="100002",
                role="Pod Lead",
            ))

        db.session.commit()
        print("✓ Seed data inserted.")


if __name__ == "__main__":
    seed()
