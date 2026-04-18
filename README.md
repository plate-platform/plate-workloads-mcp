# Plate Workloads MCP Server

A Model Context Protocol (MCP) server for the Plate Workloads API. This server enables AI agents to interact with the Plate service for managing Kubernetes projects, deployments, environments, and test automation.

## Features

The MCP server provides tools for:

- **Health Check**: Verify the Plate service is running
- **Projects**: Create, read, update, and delete application projects
- **Deployments**: Manage Kubernetes deployments and trigger new deployments
- **Environments**: Manage namespaces/environments
- **Platform Queries**: Query resources by platform
- **Dashboard**: Get aggregated statistics and system health
- **App Management**: Start, stop, scale, and restart applications
- **Deployment Management**: Low-level Kubernetes deployment operations
- **Test Automation**: Manage test projects, suites, cases, runs, and generate tests with AI

## Installation

### Prerequisites

- Python 3.10 or higher
- The Plate service running (default: `http://localhost:8080`)

### Install from source

```bash
cd plate/mcp-servers/plate-workloads-mcp
pip install -e .
```

### Using uv (recommended)

```bash
cd plate/mcp-servers/plate-workloads-mcp
uv pip install -e .
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `PLATE_SERVICE_API_URL` | Base URL for the Plate Workloads API | `http://localhost:8080` |

## Usage

### Running the server

```bash
# Using the installed script
plate-workloads-mcp

# Or directly with Python
python -m plate_service_mcp.server
```

### VS Code Configuration

Add the following to your VS Code settings to use with GitHub Copilot:

```json
{
  "github.copilot.chat.mcpServers": {
    "plate-idp": {
      "command": "plate-workloads-mcp",
      "env": {
        "PLATE_SERVICE_API_URL": "http://localhost:8080"
      }
    }
  }
}
```

Or if using uv:

```json
{
  "github.copilot.chat.mcpServers": {
    "plate-idp": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/plate/mcp-servers/plate-workloads-mcp", "plate-workloads-mcp"],
      "env": {
        "PLATE_SERVICE_API_URL": "http://localhost:8080"
      }
    }
  }
}
```

### Claude Desktop Configuration

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "plate-idp": {
      "command": "plate-workloads-mcp",
      "env": {
        "PLATE_SERVICE_API_URL": "http://localhost:8080"
      }
    }
  }
}
```

## Available Tools

### Health

| Tool | Description |
|------|-------------|
| `service_health_check` | Check if the Plate service is healthy |

### Projects

| Tool | Description |
|------|-------------|
| `service_list_projects` | List all projects |
| `service_get_project` | Get a specific project |
| `service_create_project` | Create a new project |
| `service_update_project` | Update a project |
| `service_delete_project` | Delete a project |

### Deployments

| Tool | Description |
|------|-------------|
| `service_list_deployments` | List all deployments |
| `service_get_deployment` | Get deployment details |
| `service_get_deployment_logs` | Get deployment logs |
| `service_deploy` | Trigger a deployment |

### Environments

| Tool | Description |
|------|-------------|
| `service_list_environments` | List all environments |
| `service_get_environment` | Get environment details |
| `service_create_environment` | Create a new environment |

### Platform Queries

| Tool | Description |
|------|-------------|
| `service_list_projects_by_platform` | Get projects on a platform |
| `service_list_deployments_by_platform` | Get deployments on a platform |
| `service_list_environments_by_platform` | Get environments on a platform |
| `service_get_platform_summary` | Get full platform summary |

### Dashboard

| Tool | Description |
|------|-------------|
| `service_get_dashboard_stats` | Get dashboard statistics |
| `service_get_system_health` | Get system health |

### App Management

| Tool | Description |
|------|-------------|
| `service_get_app_status` | Get app status across environments |
| `service_scale_app` | Scale an application |
| `service_start_app` | Start an application |
| `service_stop_app` | Stop an application |
| `service_restart_app` | Restart an application |

### Deployment Management (Kubernetes)

| Tool | Description |
|------|-------------|
| `service_get_k8s_deployment_status` | Get K8s deployment status |
| `service_scale_k8s_deployment` | Scale a K8s deployment |
| `service_start_k8s_deployment` | Start a K8s deployment |
| `service_stop_k8s_deployment` | Stop a K8s deployment |
| `service_restart_k8s_deployment` | Restart a K8s deployment |

### Test Automation

| Tool | Description |
|------|-------------|
| `service_list_test_projects` | List test projects |
| `service_get_test_project` | Get test project details |
| `service_create_test_project` | Create a test project |
| `service_delete_test_project` | Delete a test project |
| `service_list_test_suites` | List test suites |
| `service_get_test_suite` | Get test suite details |
| `service_create_test_suite` | Create a test suite |
| `service_export_test_suite` | Export as Playwright code |
| `service_list_test_cases` | List test cases |
| `service_get_test_case` | Get test case details |
| `service_create_test_case` | Create a test case |
| `service_list_test_runs` | List test runs |
| `service_get_test_run` | Get test run details |
| `service_create_test_run` | Trigger a test run |
| `service_generate_test` | Generate test from prompt |

## Example Interactions

Once configured, you can ask your AI agent questions like:

- "List all projects"
- "Show me the deployments in namespace 'production'"
- "Scale my-app to 5 replicas in staging"
- "Get the dashboard statistics"
- "Create a test suite for the login flow"
- "Generate a test for user registration"
- "Start the payment service in dev environment"
- "What's the status of my-app?"

## License

MIT
