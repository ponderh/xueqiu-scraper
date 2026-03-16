# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is the **BMAD Framework** (Business Model Automation and Design) - a comprehensive software development methodology system that provides AI-powered workflow automation. The project contains workflow definitions, agent configurations, and templates for guiding software development processes.

### Modules

- **BMM** (Business Model Management) - General software development workflows
- **CIS** (Creative Innovation Studio) - Innovation, design thinking, brainstorming, problem solving
- **GDS** (Game Development Studio) - Game development-specific workflows
- **TEA** (Test Architecture) - Testing and quality assurance methodologies
- **Core** - Universal workflows available across all modules

## Available Commands

The framework provides slash commands starting with `/bmad-`. Key commands include:

### Core (Anytime)
- `/bmad-help` - Get workflow guidance and next steps
- `/bmad-brainstorming` - Interactive idea generation
- `/bmad-party-mode` - Multi-agent discussions

### BMM Module
- `/bmad-bmm-create-prd` - Create Product Requirements Document
- `/bmad-bmm-create-architecture` - Create technical architecture
- `/bmad-bmm-create-epics-and-stories` - Break down into epics and stories
- `/bmad-bmm-sprint-planning` - Generate sprint plan
- `/bmad-bmm-quick-spec` - Quick spec for small tasks
- `/bmad-bmm-quick-dev` - Quick development for simple tasks

### GDS Module (Game Development)
- `/bmad-gds-game-brief` - Define game vision
- `/bmad-gds-gdd` - Create Game Design Document
- `/bmad-gds-game-architecture` - Technical game systems design

### TEA Module (Testing)
- `/bmad-tea-testarch-framework` - Initialize test framework
- `/bmad-tea-testarch-atdd` - Acceptance test driven development
- `/bmad-tea-testarch-ci` - Setup CI/CD quality pipeline

### CIS Module (Innovation)
- `/bmad-cis-brainstorming` - Guided brainstorming
- `/bmad-cis-design-thinking` - Human-centered design processes
- `/bmad-cis-innovation-strategy` - Disruption opportunities

## Project Structure

```
_bmad/                    # Main framework directory
├── _config/              # Configuration files
│   ├── bmad-help.csv    # Workflow catalog
│   └── manifest.yaml    # Module manifests
├── bmm/                  # Business Model Management module
├── cis/                 # Creative Innovation Studio
├── gds/                 # Game Development Studio
├── tea/                 # Test Architecture
└── core/                # Core workflows and tasks
.claude/commands/        # Claude Code command definitions
```

## Usage

This is a methodology framework, not a traditional application. There is no build process, linting, or tests to run within this project itself.

To use BMAD workflows:
1. Use `/bmad-help` to understand what to do next in your development process
2. Use specific `/bmad-*` commands to trigger workflows
3. Workflows will prompt for necessary information and generate artifacts in `_bmad-output/`

## Configuration

User preferences are stored in `_bmad/<module>/config.yaml`:
- `user_name` - Your name
- `communication_language` - Preferred language
- `output_folder` - Where workflow artifacts are saved

The current user is "ponder" with Chinese as the communication language.
