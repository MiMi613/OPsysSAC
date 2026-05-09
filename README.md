# System-as-Code Pipeline

This pipeline is a template for creating System-as-Code (SaC) repositories.
It is designed for GitLab CI and provides a ready-made structure under pipeline/SAC/.

## What it does

- `dependency_check_template`: template dependency checks when required config files exist.
- `syntax_check_template`: runs template syntax checks against required config files.
- `consistency_check_template`: runs generic cross-file consistency checks.
- `validate_System_As_Code`: validates required config files and layout.
- `unit_tests_template`: runs template unit-test checks against required config files.
- `doccumentation_generation`: generates a simple inventory artifact of pipeline files.

## How to use

1. Drop your SysML v2 files into `pipeline/SAC/config/model/`.
   The pipeline auto-discovers all `*.sysml` files — no other configuration needed.
2. Commit the pipelines layout.
3. Run the pipeline to validate and generate artifacts.

If you use the summon bootstrap pipeline, it clones the SAC template, copies files into the repo, and pushes the commit back automatically using `CI_JOB_TOKEN` (push must be allowed for job tokens in the project settings). If puhs cannot be allowed, then the repo must be hard coded in the pipeline.

Template config examples are provided as files:
- [config/model/requirements.sysml](config/model/requirements.sysml)
- [config/model/system.sysml](config/model/system.sysml)
- [config/model/components.sysml](config/model/components.sysml)
- [config/script-map.yaml](config/script-map.yaml)

## SaC layout

```
pipeline/SAC/
  config/            # System-as-Code configuration
  docs/              # Generated documentation artifacts
  scripts/           # Helper scripts for pipeline workflows
  tests/             # Test assets for policies and modules
```

## Minimal required files

- These files are the only required project-specific inputs. Everything else is template-owned.
- No extra scripts are required from adopters; the template provides all pipeline scripts.
- To use different script names or locations, edit [config/script-map.yaml](config/script-map.yaml).
- File discovery is handled by the scripts (not the pipeline). If you need explicit file paths,
  store them in your SysML configs or add a separate mapping file and have scripts read it.
