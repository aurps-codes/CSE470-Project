from app.services import dashboard_service


# Dashboards (one per role)

def get_student_dashboard(student):
    return dashboard_service.get_student_dashboard(student)


def get_teacher_dashboard(teacher):
    return dashboard_service.get_teacher_dashboard(teacher)


def get_parent_dashboard(parent):
    return dashboard_service.get_parent_dashboard(parent)


def get_admin_dashboard(admin):
    return dashboard_service.get_admin_dashboard(admin)


# Parent links (student shares their dashboard with a parent)

def link_parent(student, data):
    parent = dashboard_service.link_parent(student, data.parent_email)
    return {"message": f"{parent['full_name']} can now see your dashboard."}


def unlink_parent(student, parent_id):
    dashboard_service.unlink_parent(student, parent_id)
    return {"message": "Parent removed."}


# Saved posts

def list_saved_posts(user):
    return dashboard_service.list_saved_posts(user)


def save_post(user, post_id):
    dashboard_service.save_post(user, post_id)
    return {"message": "Saved to your dashboard."}


def unsave_post(user, post_id):
    dashboard_service.unsave_post(user, post_id)
    return {"message": "Removed from saved."}
