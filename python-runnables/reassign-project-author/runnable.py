import logging

import dataiku
from dataiku.runnables import Runnable

logger = logging.getLogger(__name__)


class ReassignProjectAuthorMacro(Runnable):
    def __init__(self, project_key, config, plugin_config):
        self.project_key = project_key
        self.new_owner = config.get("new_owner", "").strip()
        self.dry_run = config.get("dry_run", True)
        self.client = dataiku.api_client()

    def get_progress_target(self):
        return (None, "NONE")

    def run(self, progress_callback):
        if not self.new_owner:
            return _error_html("No owner selected. Please choose an active user.")

        # Build set of disabled user logins
        try:
            all_users = self.client.list_users()
        except Exception as e:
            return _error_html(f"Could not list users: {e}")

        disabled_logins = {u["login"] for u in all_users if not u.get("enabled", True)}

        if not disabled_logins:
            return _info_html("No disabled users found on this instance — nothing to reassign.")

        # Scan all projects
        try:
            all_projects = self.client.list_projects()
        except Exception as e:
            return _error_html(f"Could not list projects: {e}")

        affected = []
        errors = []

        for proj_summary in all_projects:
            project_key = proj_summary.get("projectKey", "")
            # DSS returns "ownerLogin" in list_projects() but stores "owner" in params.json
            owner = proj_summary.get("ownerLogin") or proj_summary.get("owner", "")

            if owner not in disabled_logins:
                continue

            entry = {
                "projectKey": project_key,
                "name": proj_summary.get("name", project_key),
                "previousOwner": owner,
            }

            if not self.dry_run:
                try:
                    project = self.client.get_project(project_key)
                    perms = project.get_permissions()
                    perms["owner"] = self.new_owner
                    project.set_permissions(perms)
                except Exception as e:
                    logger.error("Failed to reassign %s: %s", project_key, e)
                    errors.append({"projectKey": project_key, "name": entry["name"], "error": str(e)})
                    continue

            affected.append(entry)

        return _build_result_html(affected, errors, self.new_owner, self.dry_run)


# ── HTML helpers ────────────────────────────────────────────────────────────

def _error_html(message):
    return f"<div class='alert alert-error'><strong>Error:</strong> {message}</div>"


def _info_html(message):
    return f"<div class='alert alert-info'>{message}</div>"


def _build_result_html(affected, errors, new_owner, dry_run):
    if dry_run:
        banner = (
            "<div class='alert alert-info'>"
            "<strong>Dry run — no changes applied.</strong> "
            "Uncheck <em>Dry Run</em> and re-run to apply."
            "</div>"
        )
    elif not affected and not errors:
        return _info_html("No affected projects found — all project owners are active users.")
    else:
        count = len(affected)
        banner = (
            f"<div class='alert alert-success'>"
            f"<strong>Done.</strong> {count} project(s) reassigned to "
            f"<strong>{new_owner}</strong>."
            f"</div>"
        )

    rows = ""
    for p in affected:
        rows += (
            f"<tr>"
            f"<td><code>{p['projectKey']}</code></td>"
            f"<td>{p['name']}</td>"
            f"<td><code>{p['previousOwner']}</code></td>"
            f"<td><code>{new_owner}</code></td>"
            f"</tr>"
        )

    error_rows = ""
    for e in errors:
        error_rows += (
            f"<tr class='error'>"
            f"<td><code>{e['projectKey']}</code></td>"
            f"<td>{e['name']}</td>"
            f"<td colspan='2' style='color:red'>{e['error']}</td>"
            f"</tr>"
        )

    if not rows and not error_rows:
        rows = "<tr><td colspan='4' style='text-align:center'>No projects with disabled owners found.</td></tr>"

    total = len(affected) + len(errors)
    return f"""
{banner}
<h4>Affected Projects ({total})</h4>
<table class="table table-bordered table-striped table-condensed">
  <thead>
    <tr>
      <th>Project Key</th>
      <th>Project Name</th>
      <th>Previous Owner</th>
      <th>New Owner</th>
    </tr>
  </thead>
  <tbody>
    {rows}
    {error_rows}
  </tbody>
</table>
"""
