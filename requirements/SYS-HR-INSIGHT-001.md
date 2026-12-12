---
id: SYS-HR-INSIGHT-001
status: confirmed
level: system
layer: need
owner: alxmax
---

# HR sees who needs attention and who is away, in one place

> The stakeholder need the live backend serves: an HR practitioner checks retention
> risk and leave requests without a spreadsheet, and a technical reader can see and
> call the same data through a documented API.

## Description
Every bullet below is binding.
- An HR practitioner sees each employee's retention-risk label and the signals behind it.
- An HR practitioner can record a leave request and see it listed with the other requests.
- A technical reader can call the same data and scoring through a documented HTTP API.
- The dashboard stays readable when the API is unreachable, from the data inlined in the page.

## Cases
CASE-1
  Given  the live dashboard and a reachable API
  When   an HR practitioner submits a valid leave request
  Then   the request appears in the list of stored requests without reloading the page
CASE-2
  Given  the dashboard opened from disk with no network
  When   the page loads
  Then   every tab renders from the inlined data and the header reads "Offline snapshot"
