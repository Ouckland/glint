# Glint Architecture

Glint is a Django monolith, not a collection of services.

## Runtime

- Django 5.2
- Django REST Framework
- PostgreSQL
- Django templates
- Vanilla JavaScript/CSS
- WhiteNoise and Gunicorn

No React, Vue, Redis, Celery, or microservice stack is planned.

## Applications

### projects

Owns repository/project records, URL normalization, GitHub metadata, cached star counts, synchronization state, and repository uniqueness.

### widgets

Owns widget configurations, public widget APIs, embeddable static assets, and widget events.

### accounts

Studio requires Django authentication and user ownership. The repository does not currently contain an application or ownership relationship for this. Studio preparation should introduce or configure this minimally, using Django's built-in authentication.

### community

Not implemented. Future Community code must remain separate from private Studio management and should reference or publish shared project records rather than duplicate them.

## Data boundaries

- A Project may be private and exist without a Widget.
- A Project may use one or more Widgets.
- A Project may not appear in future Community.
- A future Community publication state or publication model should not force Widget or private ownership state.
- Public Widget APIs should expose only public project display data and widget configuration.
- Studio/private views must enforce object ownership and never rely on hidden IDs or public IDs alone.

## Current ownership status

No ownership field exists on `Project` or `WidgetConfig`. No Studio authenticated interface exists. Django's built-in `auth` app and Django admin are available, but admin access is not Studio user ownership.

Studio implementation requires a migration adding an owner relationship from user identity to projects and/or an ownership policy that WidgetConfig follows through Project ownership.

## Public and private surfaces

Public:

- widget configuration GET API;
- widget event POST API;
- static embed assets;
- health endpoint.

Private:

- Django admin (not Studio);
- future Studio project/widget CRUD;
- future Studio analytics.

## Widget refresh

Public Widget reads attempt timestamp-based GitHub synchronization. Failed synchronization preserves cached metadata. GitHub refresh behavior should be monitored and tested against the real provider because live count accuracy is a critical product requirement.
