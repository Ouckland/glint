# Glint Studio — Build Specification

**Product:** Glint  
**Target:** 2  
**Status:** Planned  
**Priority:** Next major development target  
**Architecture:** Django monolith  
**Frontend:** Django templates, HTML, CSS and vanilla JavaScript

---

## Audit note

This document is the supplied implementation reference. Preparation audit findings:

- `projects.Project` and `widgets.WidgetConfig` exist, but neither has user ownership.
- Django authentication is installed, but no Studio account app/interface or Studio ownership policy exists.
- Public Widget APIs and static embed delivery exist.
- Studio should reuse these records/services; it should not create a separate project model.
- Live GitHub star-count synchronization could not be conclusively verified in this audit environment.
- Studio implementation should begin with authentication/ownership once its existing-data migration strategy is approved.

---

# 1. Product overview

Glint Studio is the private management workspace for developers using Glint.

It gives developers one place to manage their GitHub projects, configure Glint Widgets, generate embed snippets, preview their widgets and understand how visitors interact with them.

Studio is not a separate product or a replacement for GitHub. It is the management interface connecting Glint's existing project and widget functionality.

Its primary purpose is to make Glint Widget easy to configure, deploy and monitor.

## Product structure

Glint has three connected targets:

1. Glint Widget — embeddable project-support widget.
2. Glint Studio — private project and widget management.
3. Glint Community — public project discovery and engagement.

This specification covers Studio only.

Community must not be implemented as part of this target.

# 2. Product principles

Studio must follow these principles:

- Simple before comprehensive.
- Project-centred rather than dashboard-centred.
- Private by default.
- Clear separation between public widget data and private management data.
- Reuse existing Widget and Project functionality.
- Do not duplicate GitHub repository information unnecessarily.
- Avoid features that do not improve the core workflow.
- Keep the interface fast, responsive and easy to navigate.
- Make important actions obvious.
- Do not require a user to publish a project publicly to use a widget.

# 3. Primary user journey

The main workflow should be:

1. A developer creates a Glint account.
2. The developer opens Studio.
3. The developer adds a GitHub repository.
4. Glint retrieves and stores the repository's public metadata.
5. The developer opens the project workspace.
6. The developer creates a widget for that project.
7. The developer configures its appearance and behaviour.
8. The developer previews the widget.
9. Glint generates an embed snippet.
10. The developer copies the snippet into their website.
11. Glint records widget impressions and CTA clicks.
12. The developer returns to Studio to view performance.

This journey is the primary definition of a successful Studio MVP.

# 4. Application architecture

Use the existing Django monolith.

Expected app responsibilities:

## `projects`

Responsible for:

- Project records.
- GitHub repository identity.
- Repository metadata.
- Star-count synchronization.
- Project ownership.
- Private project management.

## `widgets`

Responsible for:

- Widget configurations.
- Public widget identifiers.
- Widget rendering and delivery.
- Public widget API.
- Embed functionality.
- Widget event collection.
- Analytics aggregation.

## `accounts`

Introduce only if the existing authentication implementation does not already provide the necessary functionality.

Responsible for:

- Registration.
- Login.
- Logout.
- User identity.
- Authentication-related views and forms.

Use Django's built-in authentication framework.

## Future `community`

Do not implement it in this target.

Keep the architecture capable of supporting public project publication later without requiring Community functionality now.

Studio does not need a dedicated Django app merely because it is a separate user-facing experience.

# 5. Data model requirements

Inspect the existing models before changing anything.

Extend existing models rather than creating duplicate representations of the same project or widget.

The following describes the required data relationships, not an instruction to blindly recreate these models.

## Project

A project should have:

- Unique internal ID.
- Owner.
- GitHub repository URL.
- Repository owner/name or normalized identifier.
- Display name.
- Description.
- GitHub star count.
- Relevant repository metadata.
- Last successful synchronization timestamp.
- Creation timestamp.
- Updated timestamp.

Requirements:

- A project belongs to a user.
- A user can own multiple projects.
- A project should have a unique normalized repository identity where appropriate.
- Do not allow duplicate project records for the same repository and owner.
- Preserve existing metadata synchronization behaviour.
- Failed GitHub refreshes must not overwrite valid cached metadata with invalid values.

## WidgetConfig

A widget configuration should:

- Belong to a project.
- Have a unique public identifier.
- Have an owner-access path through its project.
- Store appearance and behaviour settings.
- Support existing inline and floating modes.
- Support existing light and dark themes.
- Support existing widget settings, including message, CTA label and star-count visibility.
- Have creation and update timestamps.

A project may have multiple widget configurations if the current model supports or can safely support this.

Do not introduce a new configuration model if the existing `WidgetConfig` already provides these capabilities.

## WidgetEvent

Preserve the existing event model.

It should support:

- Widget impressions.
- CTA clicks.
- Associated widget configuration.
- Event timestamp.
- Any existing metadata needed for aggregation.

Avoid collecting unnecessary personal visitor information.

Do not expose raw event data publicly.

# 6. Authentication and account management

Studio requires authenticated access.

Implement:

- Registration.
- Login.
- Logout.
- Authenticated Studio routes.
- A protected management area.
- Basic account information.
- Appropriate session and CSRF handling.

Use Django's standard authentication mechanisms.

Do not introduce social login or GitHub OAuth in this MVP unless an existing implementation already supports it and there is a clear reason to retain it.

Adding a public GitHub repository should not require repository write permissions.

The Widget must continue to function independently of Studio login.

## Access control requirements

Every private management operation must verify ownership.

A user must not be able to:

- View another user's private project.
- Edit another user's project.
- Delete another user's project.
- View another user's widget settings.
- Modify another user's widget.
- Access another user's analytics.

Do not rely on hiding links or buttons in templates.

Enforce access control in the server-side views, services and API endpoints.

Use appropriate HTTP responses for unauthorized and nonexistent resources without leaking private information.

# 7. Studio interface structure

Studio should have a persistent, simple application shell.

Suggested navigation:

- Overview
- Projects
- Widgets
- Settings

The project workspace should provide contextual navigation for:

- Overview
- Widgets
- Analytics
- Settings

Avoid unnecessary navigation complexity.

## 7.1 Overview

The Studio overview is the user's starting point.

It should provide:

- Total projects.
- Total widgets.
- Total impressions.
- Total CTA clicks.
- Recent projects.
- Recent widget activity.
- Quick actions to add a project and create a widget.

The overview must not become a giant analytics dashboard.

Use a small number of meaningful metrics and useful activity summaries.

Empty state:

When a user has no projects, explain how to add their first GitHub repository and provide a clear action.

Do not show meaningless zero-filled charts or fake activity.

## 7.2 Projects

The Projects page lists repositories managed by the current user.

Each project entry should display relevant information:

- Project name.
- Repository owner/name.
- Description where available.
- GitHub star count.
- Last synchronization status or time.
- Number of configured widgets, where available.

Actions:

- Add project.
- Open project.
- Refresh GitHub metadata.
- Edit supported project information.
- Remove project.

Project removal must have a confirmation step and must account for its associated widget configurations and events.

Do not silently destroy related data without an explicit and deliberate deletion policy.

## 7.3 Add project

The developer should be able to add a public GitHub repository using its URL.

Expected workflow:

1. Enter repository URL.
2. Validate and normalize the URL.
3. Identify repository owner and name.
4. Check whether the repository already exists in the user's projects.
5. Retrieve metadata from GitHub.
6. Display useful repository information for confirmation.
7. Save the project under the authenticated user.

Handle:

- Invalid URLs.
- Unsupported GitHub URL formats.
- Nonexistent repositories.
- Private or inaccessible repositories.
- GitHub API rate limits.
- Network errors.
- Duplicate repositories.

Do not trust user-submitted owner/name values without validating the repository through GitHub.

Preserve the existing GitHub integration rather than introducing a second implementation.

## 7.4 Project workspace

Each project should have a dedicated management page.

Display:

- Project name.
- Repository link.
- Description.
- Star count.
- Last metadata synchronization.
- Widget configurations associated with the project.
- Relevant project actions.

Primary action:

**Create widget**

The workspace should make the next step obvious.

## 7.5 Widgets

The Widgets page lists widget configurations belonging to the authenticated user.

Display:

- Widget name or associated project.
- Widget placement.
- Theme.
- Creation date.
- Status, if the existing model supports it.

Actions:

- Create widget.
- Configure widget.
- Preview widget.
- Copy embed snippet.
- View analytics.
- Delete widget.

Do not expose private widget configuration details through unauthenticated management endpoints.

## 7.6 Widget creation and configuration

The configuration interface must reuse the existing WidgetConfig model and public API.

The user should be able to configure all currently supported options.

At minimum, inspect the existing implementation for:

- Inline or floating placement.
- Light or dark theme.
- Widget message.
- CTA button label.
- Star-count visibility.
- Other existing supported visual options.

Do not invent configuration options that the widget engine does not implement.

The configuration screen should provide:

- Clear form labels.
- Sensible defaults.
- Save action.
- Validation feedback.
- Preview.
- Embed snippet generation.

A saved configuration should be reflected in the widget preview and generated embed code.

Avoid introducing a separate frontend framework.

## 7.7 Widget preview

The preview should render the actual existing widget implementation wherever practical.

It must reflect the selected configuration.

Avoid maintaining a second, visually different preview implementation that can drift from the real widget.

Support previewing:

- Floating widget.
- Inline widget.
- Light theme.
- Dark theme.

Preview functionality should not accidentally create production analytics events.

If a preview-specific mechanism is necessary, implement it safely and document how preview traffic is excluded from analytics.

## 7.8 Embed snippet

Studio should generate the correct embed code for the selected widget.

Requirements:

- Use the existing public widget identifier.
- Use the actual supported script URL.
- Preserve existing widget initialization requirements.
- Avoid hardcoded local development URLs.
- Support production deployment configuration.
- Provide a copy-to-clipboard action.
- Show a useful success or failure message.
- Explain where the snippet should be placed.

Do not change the public embed contract without a clear migration plan.

The generated snippet must be compatible with ordinary HTML websites and should not require React, Vue or another framework.

## 7.9 Analytics

Studio should display analytics for the user's widgets.

Use existing WidgetEvent data.

MVP metrics:

- Total impressions.
- Total CTA clicks.
- Click-through rate.
- Recent activity.

Where useful, allow filtering by:

- Widget.
- Project.
- Date range.

Use server-side aggregation and sensible query limits.

Do not fetch every raw event to calculate summary metrics.

Do not introduce Redis, Celery or an external analytics service for the MVP.

Clearly distinguish:

- Impressions: widget render/impression events as defined by the existing implementation.
- CTA clicks: clicks on the widget's GitHub call-to-action.
- Click-through rate: clicks divided by impressions, expressed as a percentage.

Handle zero impressions without division errors.

Do not fabricate historical analytics.

## 7.10 Settings

Provide a minimal account settings page.

MVP scope:

- Display account information.
- Update supported profile fields.
- Change password using Django's built-in forms and validation.
- Logout.

Do not introduce billing, subscriptions, teams, organizations, invitations or advanced account settings in this target.

# 8. User interface and experience direction

Studio should feel like a modern developer tool.

Design references for the intended quality and restraint:

- Linear: clear hierarchy and polished workspace layout.
- Raycast: developer-focused visual details and compact interactions.
- Vercel: clean functional presentation and restrained design.

These are references, not interfaces to copy.

Requirements:

- Consistent spacing and typography.
- Clear visual hierarchy.
- Restrained use of colour.
- Clean tables and lists.
- Thoughtful empty states.
- Responsive layouts.
- Accessible forms and controls.
- Keyboard-friendly interactions.
- Visible loading, success and error states.
- Light and dark appearance support where appropriate.

Avoid:

- Generic SaaS dashboard templates.
- Excessive gradients.
- Too many cards.
- Decorative charts without meaningful data.
- Excessive animations.
- Oversized headings inside the management workspace.
- Unnecessary nested navigation.

Studio should feel like a focused workspace, not an administrative control panel.

# 9. Security requirements

Security is a core requirement.

Implement and test:

- Authentication on private Studio pages.
- Ownership checks on every private project and widget operation.
- CSRF protection.
- Server-side validation.
- Safe template rendering.
- Safe handling of user-supplied URLs.
- Secure session configuration.
- Appropriate permission checks.
- No exposure of secret environment variables.
- No exposure of private project information through public widget endpoints.
- No unsafe deletion behaviour.

Public Widget endpoints must continue to work without requiring Studio authentication.

Do not add GitHub write permissions.

# 10. Testing requirements

Tests must cover the main Studio workflows.

## Authentication

- Registration.
- Login.
- Logout.
- Anonymous access restrictions.

## Project management

- Add a valid public repository.
- Reject invalid repository URLs.
- Handle unavailable repositories.
- Handle GitHub API failures.
- Prevent duplicate repository records.
- Ensure project ownership is correct.
- Prevent cross-user project access.
- Verify metadata synchronization behaviour.

## Widget management

- Create a widget.
- Update a widget.
- Delete a widget safely.
- Verify ownership restrictions.
- Verify existing configuration options.
- Verify generated embed snippets.

## Analytics

- Correct impression totals.
- Correct CTA click totals.
- Correct click-through rate.
- Zero-impression handling.
- Widget-specific analytics.
- User ownership restrictions.
- Preview traffic exclusion if implemented.

## Regression testing

Existing Widget functionality must remain intact.

Run the existing test suite after each meaningful implementation phase.

Do not remove or weaken existing tests to make new tests pass.

# 11. Implementation phases

Build Studio incrementally.

Stop after each phase and report the results. Wait for approval before moving to the next phase.

## Phase 1 — Authentication and ownership foundation

Implement:

- Minimal account registration and login if needed.
- Studio route protection.
- Project ownership.
- Widget ownership through project relationships.
- Server-side authorization checks.
- Required migrations.
- Authentication and permission tests.

Do not redesign the Widget or build Community.

**Completion condition:** Users can authenticate and securely access only their own private project and widget records.

## Phase 2 — Studio shell and overview

Implement:

- Studio application layout.
- Navigation.
- Responsive base styles.
- Overview page.
- Empty states.
- Basic project/widget counts.
- Recent activity where real data exists.

**Completion condition:** An authenticated user can enter Studio and see a useful, functional overview.

## Phase 3 — Project management

Implement:

- Projects listing.
- Add repository workflow.
- Repository validation.
- GitHub metadata retrieval.
- Project workspace.
- Metadata refresh.
- Safe project removal.

Reuse the existing GitHub integration.

**Completion condition:** A developer can manage their own GitHub projects through Studio.

## Phase 4 — Widget management

Implement:

- Widget listing.
- Widget creation.
- Widget configuration.
- Widget editing.
- Widget deletion.
- Actual widget preview.

Reuse the existing widget engine and API.

**Completion condition:** A developer can create and configure a widget for their project without manually interacting with Django admin.

## Phase 5 — Embed delivery

Implement:

- Embed snippet generation.
- Copy-to-clipboard.
- Installation instructions.
- Production-safe script URLs.
- Verification using an external test website.

**Completion condition:** A developer can copy the generated snippet and install a working widget on an independent website.

## Phase 6 — Analytics and settings

Implement:

- Overview analytics.
- Project/widget analytics.
- Recent activity.
- Date filtering where practical.
- Account settings.
- Password changes.
- Final security and regression tests.

**Completion condition:** A developer can understand widget performance and manage basic account settings.

## Phase 7 — Final verification and deployment preparation

Verify:

- PostgreSQL migrations.
- Production environment variables.
- Authentication and session security.
- Public/private endpoint separation.
- Widget embed functionality.
- External website integration.
- Responsive behaviour.
- Cross-browser functionality.
- Existing Widget regression tests.
- Production build and static files.

Do not claim production readiness without actual verification.

# 12. Explicitly out of scope

Do not implement:

- Community profiles.
- Public project submissions.
- Project discovery.
- Trending feeds.
- Likes.
- Bookmarks.
- Comments.
- Follows.
- Public community moderation.
- Billing or subscriptions.
- Team workspaces.
- Organization management.
- GitHub OAuth or write access.
- Advanced visitor tracking.
- AI-generated project descriptions.
- Notification systems.

These may be considered in later targets.

# 13. Agent working instructions

Before implementation:

1. Read this specification fully.
2. Inspect the existing codebase.
3. Read the current Widget build specification.
4. Inspect existing models and migrations.
5. Identify what can be reused.
6. Identify any conflicts between this specification and the current implementation.
7. Propose a minimal implementation plan for the current phase.

During implementation:

- Follow the existing project conventions.
- Prefer extending existing models and services.
- Avoid duplicate functionality.
- Keep the Django app count small.
- Use Django templates and vanilla JavaScript.
- Write tests for new functionality.
- Preserve existing Widget behaviour.
- Do not introduce unrelated changes.
- Do not silently skip requirements.
- Do not implement future Community features.

After each phase, report:

- What was implemented.
- Files created or modified.
- Models and migrations changed.
- Tests executed and their actual results.
- Known issues.
- Remaining work.

**Stop after each phase and wait for approval. Do not proceed automatically.**

# 14. Definition of a successful Studio MVP

Studio is successful when a developer can:

1. Register and log in.
2. Add a public GitHub repository.
3. View and manage the project.
4. Create a Glint Widget for that project.
5. Configure the widget.
6. Preview the real widget.
7. Copy a working embed snippet.
8. Install the widget on an external website.
9. Return to Studio and see real analytics.
10. Manage their account.

All private operations must be protected by authentication and ownership checks.

The existing public Widget must continue working independently of Studio.

Community remains a future target.

**The objective is a useful, dependable management workspace — not a feature-heavy dashboard.**