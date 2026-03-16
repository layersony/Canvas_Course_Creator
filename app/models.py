from app import db
from datetime import datetime


class CanvasInstance(db.Model):
    """Represents a Canvas LMS installation (e.g. a tenant/institution)."""
    __tablename__ = "canvas_instances"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False) # "Production", "Sandbox"
    base_url = db.Column(db.String(255), nullable=False)
    api_token = db.Column(db.String(512), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    courses = db.relationship("CreatedCourse", back_populates="canvas_instance")

    def __repr__(self):
        return f"<CanvasInstance {self.name}>"

class CourseType(db.Model):
    """Defines a course template — duration and linked blueprint."""
    __tablename__ = "course_types"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True) # eg "Software Engineering Full Time"
    duration_weeks = db.Column(db.Integer, nullable=False) # in weeks
    blueprint_course_id = db.Column(db.String(64), nullable=False)
    canvas_instance = db.Column(db.String(64), nullable=False, default="Flatiron")

    courses = db.relationship("CreatedCourse", back_populates="course_type")

    def __repr__(self):
        return f"<CourseType {self.name} ({self.duration_weeks}w)>"

class Staff(db.Model):
    """Staff members who can be assigned as Pod Leads."""
    __tablename__ = "staff"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True)
    canvas_user_id = db.Column(db.String(64), nullable=True)
    role = db.Column(db.String(64), nullable=False, default="Pod Lead")
    is_active = db.Column(db.Boolean, default=True)

    def __repr__(self):
        return f"<Staff {self.name} ({self.role})>"

class CreatedCourse(db.Model):
    """Audit log of every course provisioned through this tool."""
    __tablename__ = "created_courses"

    id = db.Column(db.Integer, primary_key=True)
    canvas_course_id = db.Column(db.String(64), nullable=False)
    course_name = db.Column(db.String(255), nullable=False)
    reference_code = db.Column(db.String(64), nullable=False)
    sub_account_id = db.Column(db.String(64), nullable=False)
    enrollment_term_id = db.Column(db.String(64), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    pod_lead_section_id = db.Column(db.String(64), nullable=True)
    pod_lead_staff_id = db.Column(db.Integer, db.ForeignKey("staff.id"), nullable=True)
    canvas_instance_id = db.Column(db.Integer, db.ForeignKey("canvas_instances.id"), nullable=False)
    course_type_id = db.Column(db.Integer, db.ForeignKey("course_types.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    canvas_instance = db.relationship("CanvasInstance", back_populates="courses")
    course_type = db.relationship("CourseType", back_populates="courses")
    pod_lead = db.relationship("Staff")

    def __repr__(self):
        return f"<CreatedCourse {self.course_name} [{self.canvas_course_id}]>"
