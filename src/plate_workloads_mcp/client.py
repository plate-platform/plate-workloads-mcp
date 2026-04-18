"""HTTP client for Plate Workloads API."""

import httpx
from contextvars import ContextVar
from datetime import datetime, timedelta
from typing import Any, Optional
from .config import settings

# Per-request user token — set by call_tool before each tool execution.
# ContextVar is asyncio-safe: each concurrent task sees its own value.
_request_token: ContextVar[Optional[str]] = ContextVar('_request_token', default=None)


class PlateServiceAPIError(Exception):
    """Exception raised when Plate Workloads API returns an error."""

    def __init__(self, status_code: int, detail: str, title: str = "API Error"):
        self.status_code = status_code
        self.detail = detail
        self.title = title
        super().__init__(f"{title}: {detail}")


class PlateServiceClient:
    """Client for interacting with the Plate Workloads API."""

    def __init__(self, base_url: str = "http://localhost:8088", timeout: int = 30):
        self.base_url = base_url.rstrip("/")
        self._access_token = None
        self._token_expires_at = None

        # Base headers
        headers = {"Content-Type": "application/json"}

        # Add authentication headers if configured
        if settings.auth_enabled:
            if settings.api_key:
                headers["X-API-Key"] = settings.api_key
            elif settings.service_token:
                headers["Authorization"] = f"Bearer {settings.service_token}"

        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=float(timeout),
            headers=headers
        )

    async def _get_oauth_token(self) -> str:
        """Get OAuth access token using client credentials flow."""
        if not settings.oauth_client_id or not settings.oauth_client_secret:
            raise ValueError("OAuth client credentials not configured")

        # Check if current token is still valid
        if (self._access_token and self._token_expires_at and
            datetime.now() < self._token_expires_at - timedelta(minutes=5)):
            return self._access_token

        # Request new token
        token_data = {
            "grant_type": "client_credentials",
            "client_id": settings.oauth_client_id,
            "client_secret": settings.oauth_client_secret,
        }

        if settings.oauth_scope:
            token_data["scope"] = settings.oauth_scope

        async with httpx.AsyncClient() as client:
            response = await client.post(
                settings.oauth_token_url,
                data=token_data,
                headers={"Content-Type": "application/x-www-form-urlencoded"}
            )

            if response.status_code != 200:
                raise PlateServiceAPIError(
                    status_code=response.status_code,
                    detail=f"Failed to get OAuth token: {response.text}",
                    title="OAuth Error"
                )

            token_response = response.json()
            self._access_token = token_response["access_token"]
            expires_in = token_response.get("expires_in", 3600)
            self._token_expires_at = datetime.now() + timedelta(seconds=expires_in)

            return self._access_token

    async def _ensure_auth_header(self):
        """Ensure the Authorization header is set correctly."""
        if not settings.auth_enabled:
            return

        if settings.oauth_client_id:
            # Use OAuth client credentials flow
            token = await self._get_oauth_token()
            self._client.headers["Authorization"] = f"Bearer {token}"

    async def _request(
        self,
        method: str,
        path: str,
        json: Optional[dict] = None,
        params: Optional[dict] = None
    ) -> dict[str, Any]:
        """Make an HTTP request to the Plate Workloads API."""
        await self._ensure_auth_header()

        # Per-request user token overrides the base auth header
        extra_headers = {}
        token = _request_token.get()
        if token:
            extra_headers["Authorization"] = token if token.startswith("Bearer ") else f"Bearer {token}"

        response = await self._client.request(
            method=method,
            url=path,
            json=json,
            params=params,
            headers=extra_headers
        )

        if response.status_code >= 400:
            try:
                error_data = response.json()
                raise PlateServiceAPIError(
                    status_code=response.status_code,
                    detail=error_data.get("detail", response.text),
                    title=error_data.get("title", "API Error")
                )
            except (ValueError, KeyError):
                raise PlateServiceAPIError(
                    status_code=response.status_code,
                    detail=response.text
                )

        return response.json()

    async def close(self):
        """Close the HTTP client."""
        await self._client.aclose()

    # ===== Health =====
    async def health_check(self) -> dict[str, Any]:
        """Check if the service is healthy."""
        return await self._request("GET", "/health")

    # ===== Dashboard =====
    async def get_dashboard_stats(self) -> dict[str, Any]:
        """Get aggregated statistics for the dashboard."""
        return await self._request("GET", "/api/v1/dashboard/stats")

    async def get_system_health(self) -> dict[str, Any]:
        """Get system health status."""
        return await self._request("GET", "/api/v1/dashboard/health")

    # ===== Projects (read-only, K8s-backed) =====
    async def list_projects(self, environment: str | None = None) -> dict[str, Any]:
        """Get all projects from Kubernetes, optionally filtered by environment."""
        params = {}
        if environment:
            params["environment"] = environment
        return await self._request("GET", "/api/v1/projects", params=params if params else None)

    # ===== Applications =====
    async def list_applications(
        self,
        environment: str | None = None,
        namespace: str | None = None
    ) -> dict[str, Any]:
        """List applications in a namespace/environment."""
        params = {}
        if environment:
            params["environment"] = environment
        if namespace:
            params["namespace"] = namespace
        return await self._request("GET", "/api/v1/applications", params=params if params else None)

    # ===== Environments (read-only, K8s-backed) =====
    async def list_environments(self) -> dict[str, Any]:
        """Get all environments/namespaces managed by Plate."""
        return await self._request("GET", "/api/v1/environments")

    # ===== Templates =====
    async def list_templates(self) -> dict[str, Any]:
        """List all available Helm chart templates."""
        return await self._request("GET", "/api/v1/templates")

    async def get_template(self, template_id: str) -> dict[str, Any]:
        """Get details of a specific Helm chart template."""
        return await self._request("GET", f"/api/v1/templates/{template_id}")

    # ===== GitHub Import =====
    async def import_repository(self, repository_url: str, app_name: str = "") -> dict[str, Any]:
        """Import and analyze a GitHub repository, auto-detect framework."""
        return await self._request("POST", "/api/v1/import/github", json={
            "repository_url": repository_url,
            "app_name": app_name,
        })

    # ===== Onboarding =====
    async def onboard_project(self, data: dict[str, Any]) -> dict[str, Any]:
        """Onboard a project — auto-detect framework, generate Helm chart, deploy to K8s."""
        return await self._request("POST", "/api/v1/onboard", json=data)

    async def ai_agent_onboard(self, data: dict[str, Any]) -> dict[str, Any]:
        """Queue an AI agent-assisted onboarding job via MCP."""
        return await self._request("POST", "/api/v1/onboard/ai", json=data)

    async def list_onboarded_projects(self, namespace: str = "") -> dict[str, Any]:
        """List all onboarded projects stored in Kubernetes ConfigMaps."""
        params = {}
        if namespace:
            params["namespace"] = namespace
        return await self._request("GET", "/api/v1/onboarded", params=params if params else None)

    async def get_onboarded_project(self, namespace: str, name: str) -> dict[str, Any]:
        """Get full details of a specific onboarded project."""
        return await self._request("GET", f"/api/v1/onboarded/{namespace}/{name}")

    # ===== App Management =====
    async def get_app_status(self, name: str) -> dict[str, Any]:
        """Get status of an application across all environments."""
        return await self._request("GET", f"/api/v1/apps/{name}/status")

    async def scale_app(self, name: str, environment: str, replicas: int) -> dict[str, Any]:
        """Scale an application in a specific environment."""
        return await self._request("POST", f"/api/v1/apps/{name}/scale", json={
            "environment": environment,
            "replicas": replicas,
        })

    async def start_app(self, name: str, environment: str) -> dict[str, Any]:
        """Start an application (scale from 0)."""
        return await self._request("POST", f"/api/v1/apps/{name}/start", json={
            "environment": environment,
        })

    async def stop_app(self, name: str, environment: str) -> dict[str, Any]:
        """Stop an application (scale to 0)."""
        return await self._request("POST", f"/api/v1/apps/{name}/stop", json={
            "environment": environment,
        })

    async def restart_app(self, name: str, environment: str) -> dict[str, Any]:
        """Restart an application."""
        return await self._request("POST", f"/api/v1/apps/{name}/restart", json={
            "environment": environment,
        })

    # ===== Low-level K8s Deployment Management =====
    async def get_deployment_status(self, namespace: str, name: str) -> dict[str, Any]:
        """Get status of a specific Kubernetes deployment."""
        return await self._request("GET", f"/api/v1/manage/{namespace}/{name}/status")

    async def scale_deployment(self, namespace: str, name: str, replicas: int) -> dict[str, Any]:
        """Scale a Kubernetes deployment."""
        return await self._request("POST", f"/api/v1/manage/{namespace}/{name}/scale", json={
            "replicas": replicas,
        })

    async def start_deployment(self, namespace: str, name: str) -> dict[str, Any]:
        """Start a Kubernetes deployment."""
        return await self._request("POST", f"/api/v1/manage/{namespace}/{name}/start")

    async def stop_deployment(self, namespace: str, name: str) -> dict[str, Any]:
        """Stop a Kubernetes deployment (scale to 0)."""
        return await self._request("POST", f"/api/v1/manage/{namespace}/{name}/stop")

    async def restart_deployment(self, namespace: str, name: str) -> dict[str, Any]:
        """Restart a Kubernetes deployment."""
        return await self._request("POST", f"/api/v1/manage/{namespace}/{name}/restart")

    # ===== Platform Queries =====
    async def list_projects_by_platform(self, platform_id: str) -> dict[str, Any]:
        """Get all projects linked to a specific infrastructure platform."""
        return await self._request("GET", f"/api/v1/platforms/{platform_id}/projects")

    async def list_deployments_by_platform(self, platform_id: str) -> dict[str, Any]:
        """Get all deployments running on a specific platform."""
        return await self._request("GET", f"/api/v1/platforms/{platform_id}/deployments")

    async def list_environments_by_platform(self, platform_id: str) -> dict[str, Any]:
        """Get all environments on a specific platform."""
        return await self._request("GET", f"/api/v1/platforms/{platform_id}/environments")

    async def get_platform_summary(self, platform_id: str) -> dict[str, Any]:
        """Get summary of all resources linked to a platform."""
        return await self._request("GET", f"/api/v1/platforms/{platform_id}/summary")

    # ===== Namespace Queries =====
    async def list_projects_by_namespace(self, namespace: str) -> dict[str, Any]:
        """Get all projects in a specific Kubernetes namespace."""
        return await self._request("GET", f"/api/v1/namespaces/{namespace}/projects")
