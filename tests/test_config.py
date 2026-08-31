from textwrap import dedent

from websum_to_git.config import load_config


def test_load_config_defaults_without_telegram(tmp_path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        dedent(
            """
            llm:
              provider: "openai"
              api_key: "key"
              model: "model"
            github:
              repo: "owner/repo"
            """
        ).strip(),
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config.defuddle.enabled is True
    assert config.defuddle.strip_tracking is True
    assert config.github.pat == ""
    assert config.opencli.binary == "opencli"
    assert config.opencli.window == "background"
    assert config.opencli.cdp_endpoint is None
    assert config.opencli.timeout == 60


def test_load_config_reads_opencli_section(tmp_path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        dedent(
            """
            llm:
              provider: "openai"
              api_key: "key"
              model: "model"
            github:
              repo: "owner/repo"
              pat: ""
            opencli:
              binary: "/usr/local/bin/opencli"
              window: "foreground"
              cdp_endpoint: "http://127.0.0.1:9222"
              timeout: 90
            """
        ).strip(),
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config.opencli.binary == "/usr/local/bin/opencli"
    assert config.opencli.window == "foreground"
    assert config.opencli.cdp_endpoint == "http://127.0.0.1:9222"
    assert config.opencli.timeout == 90
