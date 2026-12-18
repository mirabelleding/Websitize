from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner
from websitize.cli import app


@pytest.fixture
def repository(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Path:
    monkeypatch.chdir(tmp_path)

    return tmp_path


@pytest.mark.parametrize(
    "path",
    ["websitize.yml", "website/my config.yaml"]
)
def test_init_pages(repository: Path, path: str) -> None:
    args = ["init", "--gh-pages"]

    if path != "websitize.yml":
        args.append(path)

    result = CliRunner().invoke(app, args)

    assert result.exit_code == 0, result.output
    assert (repository / path).is_file()

    workflow = repository / ".github/workflows/pages.yml"
    data = yaml.safe_load(workflow.read_text())

    steps = data["jobs"]["deploy"]["steps"]
    build = next(
        s
        for s in steps
        if s.get("name") == "Generate website"
    )

    upload = next(
        s
        for s in steps
        if "upload-pages-artifact" in s.get("uses", "")
    )

    assert build["env"]["WEBSITIZE_CONFIG"] == path
    assert '--config "$WEBSITIZE_CONFIG"' in build["run"]
    assert f'--output {upload["with"]["path"]}' in build["run"]

    assert (
        "${{ steps.deployment.outputs.page_url }}"
        in workflow.read_text()
    )


def test_init_pages_existing_config(repository: Path) -> None:
    path = repository / "websitize.yml"
    path.write_text(
        "theme: default\noutput: custom\n"
    )

    original = path.read_bytes()
    result = CliRunner().invoke(
        app,
        ["init", "--gh-pages"],
    )

    assert result.exit_code == 0, result.output
    assert path.read_bytes() == original
    assert (
        repository / ".github/workflows/pages.yml"
    ).is_file()


def test_init_pages_existing_workflow(
    repository: Path
) -> None:
    workflow = repository / ".github/workflows/pages.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text("existing\n")

    result = CliRunner().invoke(
        app,
        ["init", "--gh-pages"],
        )

    assert result.exit_code == 1
    assert workflow.read_text() == "existing\n"
    assert not (
        repository / "websitize.yml"
    ).exists()


def test_init_pages_external_config(
    repository: Path
) -> None:
    result = CliRunner().invoke(
        app,
        ["init", "--gh-pages", "../config.yml"],
    )

    assert result.exit_code == 1
    assert not (repository / ".github").exists()


def test_init_without_pages(
    repository: Path
) -> None:
    runner = CliRunner()
    result = runner.invoke(app, ["init"])

    assert result.exit_code == 0, result.output

    assert not (repository / ".github").exists()
    assert runner.invoke(
        app, ["init"]
    ).exit_code == 1
