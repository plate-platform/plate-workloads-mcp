"""MCP Server for Plate Workloads API."""

import asyncio
import json
import os
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.server.sse import SseServerTransport
from starlette.applications import Starlette
from starlette.routing import Route
from starlette.responses import JSONResponse
from mcp.types import (
    Tool,
    TextContent,
    CallToolResult,
)

from .client import PlateServiceClient, PlateServiceAPIError, _request_token
from .config import settings


# Initialize MCP server
server = Server("plate-workloads-mcp")

# Global client instance
_client: PlateServiceClient | None = None


def get_client() -> PlateServiceClient:
    """Get or create the Plate Workloads API client."""
    global _client
    if _client is None:
        _client = PlateServiceClient(
            base_url=settings.plate_workloads_api_url,
            timeout=settings.request_timeout
        )
    return _client


def format_response(data: Any) -> str:
    """Format response data as JSON string."""
    return json.dumps(data, indent=2, default=str)


@server.list_tools()
async def list_tools() -> list[Tool]:
    """List all available tools for interacting with Plate Workloads API."""
    return [
        # ===== Health =====
        Tool(
            name="workloads_health_check",
            description="Check if the Plate Workloads service is healthy and reachable",
            inputSchema={"type": "object", "properties": {}, "required": []}
        ),

        # ===== Dashboard =====
        Tool(
            name="workloads_get_dashboard_stats",
            description="Get aggregated platform statistics: project counts, deployment counts, and health metrics",
            inputSchema={"type": "object", "properties": {}, "required": []}
        ),
        Tool(
            name="workloads_get_system_health",
            description="Get system health status including Kubernetes connectivity",
            inputSchema={"type": "object", "properties": {}, "required": []}
        ),

        # ===== Projects =====
        Tool(
            name="workloads_list_projects",
            description="List all applications/projects discovered in Kubernetes across all Plate-managed namespaces. Optionally filter by environment.",
            inputSchema={
                "type": "object",
                "properties": {
                    "environment": {
                        "type": "string",
                        "description": "Filter by environment/namespace (e.g. 'dev', 'qa', 'uat', 'prod')"
                    }
                },
                "required": []
            }
        ),

        # ===== Applications =====
        Tool(
            name="workloads_list_applications",
            description="List applications running in a specific Kubernetes namespace/environment with their status",
            inputSchema={
                "type": "object",
                "properties": {
                    "environment": {
                        "type": "string",
                        "description": "Environment name (e.g. 'dev', 'qa', 'uat', 'prod')"
                    },
                    "namespace": {
                        "type": "string",
                        "description": "Kubernetes namespace (same as environment in Plate)"
                    }
                },
                "required": []
            }
        ),

        # ===== Environments =====
        Tool(
            name="workloads_list_environments",
            description="List all Plate-managed Kubernetes namespaces (dev, qa, uat, prod) with their status",
            inputSchema={"type": "object", "properties": {}, "required": []}
        ),

        # ===== Templates =====
        Tool(
            name="workloads_list_templates",
            description="List all available Helm chart templates for deployment (spring-boot, flask, nodejs, golang, generic)",
            inputSchema={"type": "object", "properties": {}, "required": []}
        ),
        Tool(
            name="workloads_get_template",
            description="Get detailed information about a specific Helm chart template including its configurable values",
            inputSchema={
                "type": "object",
                "properties": {
                    "template_id": {
                        "type": "string",
                        "description": "Template ID (e.g. 'spring-boot', 'flask', 'nodejs', 'golang', 'generic')"
                    }
                },
                "required": ["template_id"]
            }
        ),

        # ===== GitHub Import =====
        Tool(
            name="workloads_import_repository",
            description="Analyze a GitHub repository and auto-detect its framework, runtime, and recommended Helm chart template. Use this before onboarding.",
            inputSchema={
                "type": "object",
                "properties": {
                    "repository_url": {
                        "type": "string",
                        "description": "Full GitHub repository URL (e.g. 'https://github.com/owner/repo')"
                    },
                    "app_name": {
                        "type": "string",
                        "description": "Optional: override the application name (defaults to repo name)"
                    }
                },
                "required": ["repository_url"]
            }
        ),

        # ===== Onboarding =====
        Tool(
            name="workloads_onboard_project",
            description=(
                "Onboard a project to the platform: clones the repository, detects framework, "
                "generates and pushes a Helm chart to ChartMuseum, mirrors repo to Gitea, "
                "and deploys to Kubernetes. This is the primary way to deploy new applications."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "repository_url": {
                        "type": "string",
                        "description": "GitHub repository URL to onboard"
                    },
                    "namespace": {
                        "type": "string",
                        "description": "Target Kubernetes namespace/environment ('dev', 'qa', 'uat', 'prod')"
                    },
                    "app_name": {
                        "type": "string",
                        "description": "Application name (optional, auto-detected from repo)"
                    },
                    "template_id": {
                        "type": "string",
                        "description": "Helm chart template to use (optional, auto-detected)"
                    },
                    "image_repository": {
                        "type": "string",
                        "description": "Container image repository (e.g. 'harbor.local/myapp')"
                    },
                    "image_tag": {
                        "type": "string",
                        "description": "Container image tag (default: 'latest')"
                    },
                    "ingress_host": {
                        "type": "string",
                        "description": "Ingress hostname for the application (e.g. 'myapp.local')"
                    },
                    "replicas": {
                        "type": "integer",
                        "description": "Number of replicas (default: 1)"
                    },
                    "env_vars": {
                        "type": "object",
                        "description": "Environment variables as key-value pairs",
                        "additionalProperties": {"type": "string"}
                    },
                    "auto_detect": {
                        "type": "boolean",
                        "description": "Auto-detect framework and template (default: true)"
                    }
                },
                "required": ["repository_url", "namespace"]
            }
        ),
        Tool(
            name="workloads_ai_agent_onboard",
            description="Queue an AI agent-assisted onboarding job. The AI agent analyzes the repo and determines the best deployment configuration automatically.",
            inputSchema={
                "type": "object",
                "properties": {
                    "repository_url": {
                        "type": "string",
                        "description": "GitHub repository URL to onboard"
                    },
                    "namespace": {
                        "type": "string",
                        "description": "Target Kubernetes namespace/environment"
                    },
                    "app_name": {
                        "type": "string",
                        "description": "Optional: override application name"
                    }
                },
                "required": ["repository_url", "namespace"]
            }
        ),
        Tool(
            name="workloads_list_onboarded_projects",
            description="List all projects that have been onboarded to the platform, stored as Kubernetes ConfigMaps",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {
                        "type": "string",
                        "description": "Filter by namespace/environment (optional, lists all if omitted)"
                    }
                },
                "required": []
            }
        ),
        Tool(
            name="workloads_get_onboarded_project",
            description="Get full onboarding details of a specific project including its Helm chart config, env vars, and deployment status",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {
                        "type": "string",
                        "description": "Kubernetes namespace/environment where the project is deployed"
                    },
                    "name": {
                        "type": "string",
                        "description": "Application name"
                    }
                },
                "required": ["namespace", "name"]
            }
        ),

        # ===== App Management =====
        Tool(
            name="workloads_get_app_status",
            description="Get the current status of an application across all environments (namespaces)",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Application name"}
                },
                "required": ["name"]
            }
        ),
        Tool(
            name="workloads_scale_app",
            description="Scale an application to a specific number of replicas in an environment",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Application name"},
                    "environment": {"type": "string", "description": "Target environment/namespace"},
                    "replicas": {"type": "integer", "description": "Desired replica count"}
                },
                "required": ["name", "environment", "replicas"]
            }
        ),
        Tool(
            name="workloads_start_app",
            description="Start a stopped application in a specific environment (scales from 0 to previous replica count)",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Application name"},
                    "environment": {"type": "string", "description": "Target environment/namespace"}
                },
                "required": ["name", "environment"]
            }
        ),
        Tool(
            name="workloads_stop_app",
            description="Stop an application in a specific environment (scales to 0, keeps the deployment)",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Application name"},
                    "environment": {"type": "string", "description": "Target environment/namespace"}
                },
                "required": ["name", "environment"]
            }
        ),
        Tool(
            name="workloads_restart_app",
            description="Perform a rolling restart of an application in a specific environment",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Application name"},
                    "environment": {"type": "string", "description": "Target environment/namespace"}
                },
                "required": ["name", "environment"]
            }
        ),

        # ===== Low-level K8s Deployment Management =====
        Tool(
            name="workloads_get_k8s_deployment_status",
            description="Get the detailed Kubernetes deployment status for a specific deployment by namespace and name",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Kubernetes namespace"},
                    "name": {"type": "string", "description": "Deployment name"}
                },
                "required": ["namespace", "name"]
            }
        ),
        Tool(
            name="workloads_scale_k8s_deployment",
            description="Scale a specific Kubernetes deployment to an exact replica count",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Kubernetes namespace"},
                    "name": {"type": "string", "description": "Deployment name"},
                    "replicas": {"type": "integer", "description": "Desired replica count"}
                },
                "required": ["namespace", "name", "replicas"]
            }
        ),
        Tool(
            name="workloads_start_k8s_deployment",
            description="Start a specific Kubernetes deployment",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Kubernetes namespace"},
                    "name": {"type": "string", "description": "Deployment name"}
                },
                "required": ["namespace", "name"]
            }
        ),
        Tool(
            name="workloads_stop_k8s_deployment",
            description="Stop a specific Kubernetes deployment (scale to 0)",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Kubernetes namespace"},
                    "name": {"type": "string", "description": "Deployment name"}
                },
                "required": ["namespace", "name"]
            }
        ),
        Tool(
            name="workloads_restart_k8s_deployment",
            description="Perform a rolling restart of a specific Kubernetes deployment",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Kubernetes namespace"},
                    "name": {"type": "string", "description": "Deployment name"}
                },
                "required": ["namespace", "name"]
            }
        ),

        # ===== Platform Queries =====
        Tool(
            name="workloads_list_projects_by_platform",
            description="List all projects linked to a specific infrastructure platform",
            inputSchema={
                "type": "object",
                "properties": {
                    "platform_id": {"type": "string", "description": "Platform ID"}
                },
                "required": ["platform_id"]
            }
        ),
        Tool(
            name="workloads_list_deployments_by_platform",
            description="List all deployments running on a specific platform",
            inputSchema={
                "type": "object",
                "properties": {
                    "platform_id": {"type": "string", "description": "Platform ID"}
                },
                "required": ["platform_id"]
            }
        ),
        Tool(
            name="workloads_list_environments_by_platform",
            description="List all environments/namespaces on a specific platform",
            inputSchema={
                "type": "object",
                "properties": {
                    "platform_id": {"type": "string", "description": "Platform ID"}
                },
                "required": ["platform_id"]
            }
        ),
        Tool(
            name="workloads_get_platform_summary",
            description="Get a comprehensive summary of all resources (projects, deployments, environments) linked to a platform",
            inputSchema={
                "type": "object",
                "properties": {
                    "platform_id": {"type": "string", "description": "Platform ID"}
                },
                "required": ["platform_id"]
            }
        ),

        # ===== Namespace Queries =====
        Tool(
            name="workloads_list_projects_by_namespace",
            description="List all projects/applications in a specific Kubernetes namespace",
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {"type": "string", "description": "Kubernetes namespace"}
                },
                "required": ["namespace"]
            }
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> CallToolResult:
    """Handle tool execution requests."""
    client = get_client()

    # Extract user token injected by AI Chat API and set it for this request.
    # ContextVar ensures concurrent requests never share each other's token.
    api_token = arguments.pop('_api_token', None)
    token_ctx = _request_token.set(api_token)

    try:
        result: dict[str, Any] = {}

        # ===== Health =====
        if name == "workloads_health_check":
            result = await client.health_check()

        # ===== Dashboard =====
        elif name == "workloads_get_dashboard_stats":
            result = await client.get_dashboard_stats()
        elif name == "workloads_get_system_health":
            result = await client.get_system_health()

        # ===== Projects =====
        elif name == "workloads_list_projects":
            result = await client.list_projects(environment=arguments.get("environment"))

        # ===== Applications =====
        elif name == "workloads_list_applications":
            result = await client.list_applications(
                environment=arguments.get("environment"),
                namespace=arguments.get("namespace"),
            )

        # ===== Environments =====
        elif name == "workloads_list_environments":
            result = await client.list_environments()

        # ===== Templates =====
        elif name == "workloads_list_templates":
            result = await client.list_templates()
        elif name == "workloads_get_template":
            result = await client.get_template(arguments["template_id"])

        # ===== GitHub Import =====
        elif name == "workloads_import_repository":
            result = await client.import_repository(
                repository_url=arguments["repository_url"],
                app_name=arguments.get("app_name", ""),
            )

        # ===== Onboarding =====
        elif name == "workloads_onboard_project":
            result = await client.onboard_project(arguments)
        elif name == "workloads_ai_agent_onboard":
            result = await client.ai_agent_onboard(arguments)
        elif name == "workloads_list_onboarded_projects":
            result = await client.list_onboarded_projects(
                namespace=arguments.get("namespace", "")
            )
        elif name == "workloads_get_onboarded_project":
            result = await client.get_onboarded_project(
                namespace=arguments["namespace"],
                name=arguments["name"],
            )

        # ===== App Management =====
        elif name == "workloads_get_app_status":
            result = await client.get_app_status(arguments["name"])
        elif name == "workloads_scale_app":
            result = await client.scale_app(
                arguments["name"],
                arguments["environment"],
                arguments["replicas"],
            )
        elif name == "workloads_start_app":
            result = await client.start_app(arguments["name"], arguments["environment"])
        elif name == "workloads_stop_app":
            result = await client.stop_app(arguments["name"], arguments["environment"])
        elif name == "workloads_restart_app":
            result = await client.restart_app(arguments["name"], arguments["environment"])

        # ===== Low-level K8s Deployment Management =====
        elif name == "workloads_get_k8s_deployment_status":
            result = await client.get_deployment_status(arguments["namespace"], arguments["name"])
        elif name == "workloads_scale_k8s_deployment":
            result = await client.scale_deployment(
                arguments["namespace"],
                arguments["name"],
                arguments["replicas"],
            )
        elif name == "workloads_start_k8s_deployment":
            result = await client.start_deployment(arguments["namespace"], arguments["name"])
        elif name == "workloads_stop_k8s_deployment":
            result = await client.stop_deployment(arguments["namespace"], arguments["name"])
        elif name == "workloads_restart_k8s_deployment":
            result = await client.restart_deployment(arguments["namespace"], arguments["name"])

        # ===== Platform Queries =====
        elif name == "workloads_list_projects_by_platform":
            result = await client.list_projects_by_platform(arguments["platform_id"])
        elif name == "workloads_list_deployments_by_platform":
            result = await client.list_deployments_by_platform(arguments["platform_id"])
        elif name == "workloads_list_environments_by_platform":
            result = await client.list_environments_by_platform(arguments["platform_id"])
        elif name == "workloads_get_platform_summary":
            result = await client.get_platform_summary(arguments["platform_id"])

        # ===== Namespace Queries =====
        elif name == "workloads_list_projects_by_namespace":
            result = await client.list_projects_by_namespace(arguments["namespace"])

        else:
            return CallToolResult(
                content=[TextContent(type="text", text=f"Unknown tool: {name}")],
                isError=True
            )

        return CallToolResult(
            content=[TextContent(type="text", text=format_response(result))]
        )

    except PlateServiceAPIError as e:
        return CallToolResult(
            content=[TextContent(
                type="text",
                text=f"API Error ({e.status_code}): {e.title}\n{e.detail}"
            )],
            isError=True
        )

    except Exception as e:
        return CallToolResult(
            content=[TextContent(type="text", text=f"Error: {str(e)}")],
            isError=True
        )

    finally:
        _request_token.reset(token_ctx)


async def run_server():
    """Run the MCP server in stdio mode."""
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options()
        )


async def run_sse_server(host: str = "0.0.0.0", port: int = 8092):
    """Run the MCP server in SSE mode for Kubernetes deployment."""
    import uvicorn

    sse = SseServerTransport("/messages/")

    async def handle_sse(request):
        async with sse.connect_sse(
            request.scope, request.receive, request._send
        ) as streams:
            await server.run(
                streams[0], streams[1], server.create_initialization_options()
            )

    async def health_check(request):
        return JSONResponse({"status": "healthy", "service": "plate-workloads-mcp"})

    starlette_app = Starlette(
        debug=settings.debug,
        routes=[
            Route("/health", health_check),
            Route("/sse", handle_sse),
        ],
    )

    async def app(scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith("/messages"):
            await sse.handle_post_message(scope, receive, send)
        else:
            await starlette_app(scope, receive, send)

    config = uvicorn.Config(app, host=host, port=port, log_level="info")
    server_instance = uvicorn.Server(config)
    await server_instance.serve()


def main():
    """Main entry point."""
    transport_mode = os.getenv("MCP_TRANSPORT", "stdio")

    if transport_mode == "sse":
        host = os.getenv("MCP_HOST", "0.0.0.0")
        port = int(os.getenv("MCP_PORT", "8092"))
        asyncio.run(run_sse_server(host, port))
    else:
        asyncio.run(run_server())


if __name__ == "__main__":
    main()
