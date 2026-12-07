# API reference

Generated from the FastAPI OpenAPI spec (`docs/openapi.json`). Interactive docs: `http://localhost:8000/docs`.

Auth: `POST /api/auth/login` → `access_token`; send `Authorization: Bearer <token>`. Roles: FARMER, LANDOWNER, ADMIN.

## auth

| Method | Path | Summary |
|---|---|---|
| POST | `/api/auth/register` | Register |
| POST | `/api/auth/login` | Login |
| GET | `/api/auth/me` | Me |
| PATCH | `/api/auth/me` | Update Me |
| POST | `/api/auth/change-password` | Change Password |

## profiles

| Method | Path | Summary |
|---|---|---|
| GET | `/api/profile/farmer` | Get Farmer |
| PUT | `/api/profile/farmer` | Put Farmer |
| GET | `/api/profile/owner` | Get Owner |
| PUT | `/api/profile/owner` | Put Owner |
| GET | `/api/profile/users/{user_id}` | Public Profile – Public view of another user. Contact details only after a lease request between them is accepted. |

## lands

| Method | Path | Summary |
|---|---|---|
| POST | `/api/lands` | Create Land |
| GET | `/api/lands` | Search Lands |
| GET | `/api/lands/mine` | My Lands |
| GET | `/api/lands/recommended` | Recommended Lands – AI land recommendation for the logged-in farmer (profile x land x AI crop plan). |
| GET | `/api/lands/{land_id}` | Get Land |
| PATCH | `/api/lands/{land_id}` | Update Land |
| DELETE | `/api/lands/{land_id}` | Delete Land |
| POST | `/api/lands/{land_id}/images` | Upload Image |
| POST | `/api/lands/{land_id}/farm-plan` | Land Farm Plan – Run the AI farm plan for this land (soil card + location from the listing, climate normals if no weather given). |
| GET | `/api/lands/{land_id}/suitability` | Land Suitability |
| GET | `/api/lands/{land_id}/weather` | Land Weather |

## lease requests & agreements

| Method | Path | Summary |
|---|---|---|
| GET | `/api/lease-requests` | List Requests |
| POST | `/api/lease-requests` | Create Request |
| GET | `/api/lease-requests/{req_id}` | Get Request |
| POST | `/api/lease-requests/{req_id}/withdraw` | Withdraw |
| POST | `/api/lease-requests/{req_id}/respond` | Respond |
| GET | `/api/agreements` | List Agreements |
| GET | `/api/agreements/{ag_id}` | Get Agreement |
| POST | `/api/agreements/{ag_id}/accept` | Accept Agreement |
| POST | `/api/agreements/{ag_id}/terminate` | Terminate |
| GET | `/api/agreements/{ag_id}/pdf` | Agreement Pdf |
| POST | `/api/agreements/{ag_id}/expenses` | Add Expense |
| GET | `/api/agreements/{ag_id}/expenses` | List Expenses |
| GET | `/api/agreements/{ag_id}/settlement-preview` | Settlement Preview |
| POST | `/api/agreements/{ag_id}/harvest` | Record Harvest – Record the actual harvest and sale -> final settlement -> agreement COMPLETED, land available again. |

## weather, notifications, complaints, dashboard

| Method | Path | Summary |
|---|---|---|
| GET | `/api/weather` | Weather |
| GET | `/api/notifications` | Notifications |
| POST | `/api/notifications/{nid}/read` | Mark Read |
| POST | `/api/notifications/read-all` | Mark All |
| GET | `/api/complaints` | My Complaints |
| POST | `/api/complaints` | Complain |
| GET | `/api/dashboard` | Dashboard |

## admin

| Method | Path | Summary |
|---|---|---|
| GET | `/api/admin/stats` | Stats |
| GET | `/api/admin/users` | Users |
| PATCH | `/api/admin/users/{uid}` | Set User Active |
| GET | `/api/admin/lands` | All Lands |
| PATCH | `/api/admin/lands/{lid}/status` | Set Land Status |
| GET | `/api/admin/agreements` | All Agreements |
| GET | `/api/admin/lease-requests` | All Requests |
| GET | `/api/admin/farm-plans` | All Plans |
| GET | `/api/admin/audit-logs` | Logs |
| GET | `/api/admin/complaints` | Complaints |
| PATCH | `/api/admin/complaints/{cid}` | Resolve |

## AI engine

| Method | Path | Summary |
|---|---|---|
| POST | `/api/predict/crop` | Predict Crop |
| POST | `/api/predict/yield` | Predict Yield |
| POST | `/api/predict/fertilizer` | Predict Fertilizer |
| POST | `/api/calculate/cost` | Calculate Cost |
| POST | `/api/calculate/profit` | Calculate Profit |
| POST | `/api/calculate/share` | Calculate Share |
| POST | `/api/farm-plan` | Farm Plan Endpoint |
| GET | `/api/meta/states` | States |
| GET | `/api/meta/districts` | Districts |
| GET | `/api/meta/crops` | Crops |
| GET | `/api/meta/sharing-templates` | Templates |
| GET | `/api/meta/model-reports` | Model Reports |

## health

| Method | Path | Summary |
|---|---|---|
| GET | `/health` | Health |
