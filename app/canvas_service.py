"""
canvas_service.py
All communication with the Canvas REST API lives here.
Each method raises CanvasAPIError on non-2xx responses so callers
can surface a clean message to the user.
"""
import requests
from datetime import date


class CanvasAPIError(Exception):
    pass


class CanvasService:
    def __init__(self, base_url: str, api_token: str):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
        })

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _url(self, path: str) -> str:
        return f"{self.base_url}/api/v1{path}"

    def _get(self, path: str, params: dict = None):
        resp = self.session.get(self._url(path), params=params)
        if not resp.ok:
            raise CanvasAPIError(f"GET {path} → {resp.status_code}: {resp.text}")
        return resp.json()

    def _post(self, path: str, payload: dict):
        resp = self.session.post(self._url(path), json=payload)
        if not resp.ok:
            raise CanvasAPIError(f"POST {path} → {resp.status_code}: {resp.text}")
        return resp.json()

    def _put(self, path: str, payload: dict):
        resp = self.session.put(self._url(path), json=payload)
        if not resp.ok:
            raise CanvasAPIError(f"PUT {path} → {resp.status_code}: {resp.text}")
        return resp.json()

    def _paginated_get(self, path: str, params: dict = None):
        """Follow Canvas Link-header pagination and return all items."""
        results = []
        url = self._url(path)
        while url:
            resp = self.session.get(url, params=params)
            if not resp.ok:
                raise CanvasAPIError(f"GET {path} → {resp.status_code}: {resp.text}")
            results.extend(resp.json())
            params = None  # only first request uses params; next URL is absolute
            url = self._next_url(resp)
        return results

    @staticmethod
    def _next_url(resp):
        link = resp.headers.get("Link", "")
        for part in link.split(","):
            if 'rel="next"' in part:
                return part.split(";")[0].strip().strip("<>")
        return None

    # ------------------------------------------------------------------
    # Look-ups (used to populate dropdowns)
    # ------------------------------------------------------------------

    def get_sub_accounts(self, account_id: str = "self"):
        accounts = []

        root = self._get(f"/accounts/{account_id}")
        accounts.append(root)

        subs = self._paginated_get(f"/accounts/{account_id}/sub_accounts", {"recursive": True, "per_page": 100})

        accounts.extend(subs)

        return accounts

    def get_enrollment_terms(self, account_id: str = "self"):
        data = self._get(f"/accounts/{account_id}/terms", {"per_page": 100})
        return data.get("enrollment_terms", [])

    # ------------------------------------------------------------------
    # Course creation
    # ------------------------------------------------------------------

    def create_course(
            self, 
            account_id: str, 
            name: str, 
            course_code: str,
            term_id: str, 
            start_at: date, 
            end_at: date
            ) -> dict:

        existing = self._paginated_get(
            f"/accounts/{account_id}/courses",
            {
                "search_term": name,
                "per_page": 100
            }
        )

        for course in existing:
            if course["name"].lower() == name.lower() or course["course_code"] == course_code:
                print(f"Course already exists: {course['name']} (ID: {course['id']})")
                return course
            
        payload = {
            "course": {
                "name": name,
                "course_code": course_code,
                "account_id": account_id,
                "term_id": term_id,
                "start_at": start_at.isoformat() + "T00:00:00Z",
                "end_at": end_at.isoformat() + "T00:00:00Z",
                "restrict_enrollments_to_course_dates": True,
            }
        }    
        return self._post(f"/accounts/{account_id}/courses", payload)

    def update_course_dates(self, course_id: str, start_at: date, end_at: date) -> dict:
        payload = {
            "course": {
                "event": "offer",
                "start_at": start_at.isoformat() + "T00:00:00Z",
                "end_at": end_at.isoformat() + "T00:00:00Z",
                "restrict_enrollments_to_course_dates": True,
            }
        }
        return self._put(f"/courses/{course_id}", payload)

    # ------------------------------------------------------------------
    # Sections
    # ------------------------------------------------------------------

    def create_section(self, course_id: str, section_name: str) -> dict:
        sections = self._paginated_get(
            f"/courses/{course_id}/sections",
            {"per_page": 100}
        )

        for section in sections:
            if section["name"].lower() == section_name.lower():
                print(f"Section already exists: {section['name']} (ID: {section['id']})")
                return section

        payload = {
            "course_section": {
                "name": section_name
            }
        }
        return self._post(f"/courses/{course_id}/sections", payload)

    # ------------------------------------------------------------------
    # Blueprint association & migration
    # ------------------------------------------------------------------

    def associate_with_blueprint(self, blueprint_course_id: str, associated_course_id: str) -> dict:
        """Add associated_course_id as a child of the blueprint."""
        
        course = self._get(f"/courses/{blueprint_course_id}")

        if not course.get("blueprint", False):
            raise ValueError(f"Course {blueprint_course_id} is not a Blueprint course.")

        existing = self._paginated_get(
            f"/courses/{blueprint_course_id}/blueprint_templates/default/associated_courses",
            {"per_page": 100},
        )

        for c in existing:
            if str(c["id"]) == str(associated_course_id):
                print(f"Course {associated_course_id} already associated with blueprint.")
                return c

        payload = {
            "course_ids_to_add": [associated_course_id],
            "course_ids_to_remove": [],
        }

        return self._put(
            f"/courses/{blueprint_course_id}/blueprint_templates/default/update_associations",
            payload,
        )
  
    def migrate_blueprint(self, blueprint_course_id: str) -> dict:
        """Kick off a blueprint migration to push content to associated courses."""
        return self._post(
            f"/courses/{blueprint_course_id}/blueprint_templates/default/migrations",
            {"send_notification": False},
        )

    # ------------------------------------------------------------------
    # Enrolment
    # ------------------------------------------------------------------

    def enroll_user_in_section(self, course_id: str, section_id: str, canvas_user_id: str, role: str = "DesignerEnrollment") -> dict:
        payload = {
            "enrollment": {
                "user_id": canvas_user_id,
                "type": role,
                "course_section_id": section_id,
                "enrollment_state": "invited",
                "notify": "true"
            }
        }
        return self._post(f"/courses/{course_id}/enrollments", payload)
