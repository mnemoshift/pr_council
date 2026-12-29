from google.adk.workflow import Workflow

import pr_council


def test_package_exports_root_agent_workflow() -> None:
    assert hasattr(pr_council, "agent")
    assert isinstance(pr_council.agent.root_agent, Workflow)
    assert pr_council.agent.root_agent.name == "pr_council_workflow"