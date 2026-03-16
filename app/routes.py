"""
routes.py
All Flask view functions for the Canvas Course Creator.
"""
from datetime import date, timedelta
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from app import db
from app.models import CanvasInstance, CourseType, Staff, CreatedCourse
from app.canvas_service import CanvasService, CanvasAPIError

main = Blueprint("main", __name__)

# ---------------------------------------------------------------------------
# Home / Dashboard
# ---------------------------------------------------------------------------

@main.route("/")
def index():
    recent = (CreatedCourse.query
              .order_by(CreatedCourse.created_at.desc())
              .limit(10).all())
    return render_template("index.html", recent_courses=recent)

# ---------------------------------------------------------------------------
# AJAX helpers
# ---------------------------------------------------------------------------

@main.route("/api/canvas/<int:instance_id>/sub-accounts")
def api_sub_accounts(instance_id):
    instance = CanvasInstance.query.get_or_404(instance_id)
    try:
        svc = CanvasService(instance.base_url, instance.api_token)
        accounts = svc.get_sub_accounts()
        return jsonify([{"id": a["id"], "name": a["name"]} for a in accounts])
    except CanvasAPIError as e:
        return jsonify({"error": str(e)}), 502

@main.route("/api/canvas/<int:instance_id>/enrollment-terms")
def api_enrollment_terms(instance_id):
    instance = CanvasInstance.query.get_or_404(instance_id)
    try:
        svc = CanvasService(instance.base_url, instance.api_token)
        terms = svc.get_enrollment_terms()
        return jsonify([{"id": t["id"], "name": t["name"]} for t in terms])
    except CanvasAPIError as e:
        return jsonify({"error": str(e)}), 502

@main.route("/api/canvasinstances")
def api_instance():
    instances = CanvasInstance.query.all()
    return jsonify([{"id": i.id, "name": i.name} for i in instances])

# ---------------------------------------------------------------------------
# Create Course 
# ---------------------------------------------------------------------------

@main.route("/courses/create", methods=["GET", "POST"])
def create_course():
    instances = CanvasInstance.query.all()
    course_types = CourseType.query.all()
    staff_list = Staff.query.filter_by(is_active=True).all()

    if request.method == "POST":
        # ---- Collect form data ----
        instance_id = int(request.form["instance_id"])
        course_name = request.form["course_name"].strip()
        reference_code = request.form["reference_code"].strip()
        sub_account_id = request.form["sub_account_id"]
        enrollment_term_id = request.form["enrollment_term_id"]
        course_type_id = int(request.form["course_type_id"])
        start_date_str = request.form["start_date"]
        pod_lead_staff_id = request.form.get("pod_lead_staff_id") or None
        pod_lead_role = request.form.get("pod_lead_role") or None

        instance = CanvasInstance.query.get_or_404(instance_id)
        course_type = CourseType.query.get_or_404(course_type_id)

        start_date = date.fromisoformat(start_date_str)
        end_date = start_date + timedelta(weeks=course_type.duration_weeks)

        svc = CanvasService(instance.base_url, instance.api_token)

        try:
            # 1. Create the course
            canvas_course = svc.create_course(
                account_id=sub_account_id,
                name=course_name,
                course_code=reference_code,
                term_id=enrollment_term_id,
                start_at=start_date,
                end_at=end_date,
            )
            canvas_course_id = str(canvas_course["id"])

            # 2. Create "POD LEAD" section
            section = svc.create_section(canvas_course_id, "POD LEAD")
            section_id = str(section["id"])
            
            # 3. Associate course with blueprint and migrate content
            svc.associate_with_blueprint(
                blueprint_course_id=course_type.blueprint_course_id,
                associated_course_id=canvas_course_id,
            )
            
            svc.migrate_blueprint(blueprint_course_id=course_type.blueprint_course_id)
            
            # 4. Update course dates (post-blueprint sync to ensure they stick)
            svc.update_course_dates(canvas_course_id, start_date, end_date)
            
            # 5. Enrol Pod Lead if selected
            if pod_lead_staff_id:
                staff = Staff.query.get(int(pod_lead_staff_id))
                if staff and staff.canvas_user_id:
                    svc.enroll_user_in_section(
                        course_id=canvas_course_id,
                        section_id=section_id,
                        canvas_user_id=staff.canvas_user_id,
                        role=pod_lead_role,
                    )

            # 6. Save audit record
            record = CreatedCourse(
                canvas_course_id=canvas_course_id,
                course_name=course_name,
                reference_code=reference_code,
                sub_account_id=sub_account_id,
                enrollment_term_id=enrollment_term_id,
                start_date=start_date,
                end_date=end_date,
                pod_lead_section_id=section_id,
                pod_lead_staff_id=int(pod_lead_staff_id) if pod_lead_staff_id else None,
                canvas_instance_id=instance_id,
                course_type_id=course_type_id,
            )

            db.session.add(record)
            db.session.commit()

            flash("success", "ok")
            return redirect(url_for("main.course_success",
                                    course_id=canvas_course_id,
                                    reference_code=reference_code,
                                    record_id=record.id))

        except CanvasAPIError as e:
            flash(str(e), "error")
            return redirect(url_for("main.create_course"))

    return render_template(
        "create_course.html",
        instances=instances,
        course_types=course_types,
        staff_list=staff_list,
    )

@main.route("/courses/success")
def course_success():
    course_id = request.args.get("course_id")
    reference_code = request.args.get("reference_code")
    record_id = request.args.get("record_id")
    record = CreatedCourse.query.get(record_id) if record_id else None
    return render_template("success.html",
                           course_id=course_id,
                           reference_code=reference_code,
                           record=record)

# ---------------------------------------------------------------------------
# Admin 
# ---------------------------------------------------------------------------

@main.route("/admin")
def admin():
    instances = CanvasInstance.query.all()
    course_types = CourseType.query.all()
    staff_list = Staff.query.all()
    return render_template("admin.html",
                           instances=instances,
                           course_types=course_types,
                           staff_list=staff_list)

@main.route("/admin/instances/add", methods=["POST"])
def admin_add_instance():
    inst = CanvasInstance(
        name=request.form["name"].strip(),
        base_url=request.form["base_url"].strip(),
        api_token=request.form["api_token"].strip(),
    )
    db.session.add(inst)
    db.session.commit()
    flash("Canvas instance added.", "success")
    return redirect(url_for("main.admin"))

@main.route("/admin/instances/<int:id>/update", methods=["POST"])
def admin_update_instance(id):
    inst = CanvasInstance.query.get_or_404(id)
    inst.name = request.form["name"].strip()
    inst.base_url = request.form["base_url"].strip()
    new_token = request.form.get("api_token", "").strip()
    if new_token:
        inst.api_token = new_token
    db.session.commit()
    flash("Canvas instance updated.", "success")
    return redirect(url_for("main.admin"))

@main.route("/admin/instances/<int:id>/delete", methods=["POST"])
def admin_delete_instance(id):
    inst = CanvasInstance.query.get_or_404(id)
    print('inst', inst)
    db.session.delete(inst)
    db.session.commit()
    flash("Canvas instance deleted.", "success")
    return redirect(url_for("main.admin"))

@main.route("/admin/course-types/add", methods=["POST"])
def admin_add_course_type():
    ct = CourseType(
        name=request.form["name"].strip(),
        duration_weeks=int(request.form["duration_weeks"]),
        blueprint_course_id=request.form["blueprint_course_id"].strip(),
    )
    db.session.add(ct)
    db.session.commit()
    flash("Course type added.", "success")
    return redirect(url_for("main.admin"))

@main.route("/admin/course-types/<int:id>/update", methods=["POST"])
def admin_update_course_type(id):
    ct = CourseType.query.get_or_404(id)
    ct.name = request.form["name"].strip()
    ct.duration_weeks = int(request.form["duration_weeks"])
    ct.blueprint_course_id = request.form["blueprint_course_id"].strip()
    db.session.commit()
    flash("Course type updated.", "success")
    return redirect(url_for("main.admin"))

@main.route("/admin/course-types/<int:id>/delete", methods=["POST"])
def admin_delete_course_type(id):
    ct = CourseType.query.get_or_404(id)
    db.session.delete(ct)
    db.session.commit()
    flash("Course type deleted.", "success")
    return redirect(url_for("main.admin"))

@main.route("/admin/staff/add", methods=["POST"])
def admin_add_staff():
    s = Staff(
        name=request.form["name"].strip(),
        email=request.form["email"].strip(),
        canvas_user_id=request.form.get("canvas_user_id", "").strip() or None,
        role=request.form.get("role", "Pod Lead").strip(),
    )
    db.session.add(s)
    db.session.commit()
    flash("Staff member added.", "success")
    return redirect(url_for("main.admin"))

@main.route("/admin/staff/<int:id>/update", methods=["POST"])
def admin_update_staff(id):
    st = Staff.query.get_or_404(id)
    st.name = request.form["name"].strip()
    st.email = request.form["email"].strip()
    st.canvas_user_id = request.form["canvas_user_id"].strip()
    st.role = request.form["role"].strip()
    
    if request.form["is_active"] == "1":
        st.is_active = True
    else:
        st.is_active = False

    db.session.commit()
    flash("Course type updated.", "success")
    return redirect(url_for("main.admin"))

@main.route("/admin/staff/<int:id>/delete", methods=["POST"])
def admin_delete_staff(id):
    st = Staff.query.get_or_404(id)
    db.session.delete(st)
    db.session.commit()
    flash("Staff deleted.", "success")
    return redirect(url_for("main.admin"))
