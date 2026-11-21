# SmartStock API Contract

Agreed between frontend and backend. If you change anything here, tell the team first.

Base URL (local): `http://localhost:3000`
All requests and responses use JSON.

## Data shapes

### Case
```json
{
  "id": 1,
  "itemName": "Widget B",
  "expectedLot": "LOT-1002",
  "observedLot": "LOT-1008",
  "expectedShelf": "B-01",
  "observedShelf": "B-01",
  "mismatchType": "lot",
  "priority": 5,
  "status": "open",
  "assignedTo": "Priya",
  "createdAt": "2026-11-23T10:00:00Z",
  "notes": [
    { "id": 1, "text": "Checked shelf B-01", "by": "Priya", "date": "2026-11-23T11:00:00Z" }
  ]
}
```

Field rules:
- `mismatchType`: `"lot"`, `"shelf"`, `"both"`, or `"none"` (set by the backend, not the client)
- `priority`: number set by the backend (lot mismatch = 5, shelf mismatch = 3, both = 8, none = 0)
- `status`: `"open"`, `"in_progress"`, or `"closed"`
- `assignedTo`: team member name, or `null`

### Inventory record
```json
{
  "id": 1,
  "itemName": "Widget A",
  "lot": "LOT-1001",
  "shelf": "A-03"
}
```

## Endpoints

| What you want | Request | Body | Returns |
|---|---|---|---|
| List all cases | `GET /api/cases` | none | array of Case. Optional `?status=open` |
| Get one case | `GET /api/cases/:id` | none | Case, or 404 |
| Create a case | `POST /api/cases` | `itemName`, `expectedLot`, `observedLot`, `expectedShelf`, `observedShelf` | new Case (201) |
| Update status or assignee | `PUT /api/cases/:id` | `status` and/or `assignedTo` | updated Case |
| Add a note | `POST /api/cases/:id/notes` | `text`, `by` | updated Case (201) |
| Dashboard numbers | `GET /api/summary` | none | Summary (below) |
| List inventory | `GET /api/inventory` | none | array of Inventory record |
| Health check | `GET /health` | none | `{ "status": "ok" }` |

`/health` is for the load balancer health check.

### Summary
```json
{
  "totalCases": 12,
  "byStatus": { "open": 7, "in_progress": 3, "closed": 2 },
  "byMismatchType": { "lot": 5, "shelf": 4, "both": 3 },
  "topShelves": [{ "shelf": "C-09", "count": 3 }]
}
```

## Errors
Errors return a matching HTTP status and:
```json
{ "error": "Short readable message" }
```
- 400: missing or invalid field
- 404: case not found
- 500: server error

## Mismatch rule (backend)
- `expectedLot != observedLot` -> lot mismatch (+5)
- `expectedShelf != observedShelf` -> shelf mismatch (+3)
- both -> `mismatchType = "both"`, priority 8
- neither -> `mismatchType = "none"`, priority 0
