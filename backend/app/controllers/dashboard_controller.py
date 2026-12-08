from app.services import dashboard_service


def get_student_dashboard(student):
    return dashboard_service.get_student_dashboard(student)


def link_parent(student, data):
    parent = dashboard_service.link_parent(student, data.parent_email)
    return {"message": f"{parent['full_name']} can now see your dashboard."}


def unlink_parent(student, parent_id):
    dashboard_service.unlink_parent(student, parent_id)
    return {"message": "Parent removed."}


def get_teacher_dashboard(teacher):
    return dashboard_service.get_teacher_dashboard(teacher)


def get_parent_dashboard(parent):
    return dashboard_service.get_parent_dashboard(parent)
