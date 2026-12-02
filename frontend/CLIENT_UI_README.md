# Cedarline · Broker workspace

The redesigned Cedarline user interface uses a warm-ivory, forest-green and muted-brass visual system. The navigation is organized around day-to-day brokerage tasks: Overview, Leads, Properties, Appointments, Reports, Marketing, Follow-ups, AI Assistant and Settings.

The main pages use existing FastAPI endpoints for business data and actions. The new AI Assistant provides an operator-friendly view over the hierarchical supervisor API; review actions still pass through existing approval endpoints. Client-facing pages avoid exposing internal JSON traces, model-call counters or development utilities.

## Local start (Windows CMD)

Start the existing FastAPI backend as usual; then:

```cmd
cd /d F:\Github\cedarline-ops\frontend
npm install
npm run dev
```

Open `http://localhost:3000`. `npm run build` checks the production frontend bundle. Leave `NEXT_PUBLIC_API_BASE_URL` pointing to your existing backend when using a non-default API origin.

## Main views

- `/` — operations overview from live CRM, appointment, follow-up and report APIs
- `/leads` — contacts and new enquiry intake
- `/listings` — searchable and filterable property catalog
- `/appointments` and `/approvals` — scheduling and review queues
- `/research` — buyer and seller market reporting
- `/marketing` — listing content creation and review
- `/tasks` — human follow-ups
- `/assistant` — business request coordinator, grounded recommendations and approval actions
- `/settings` — brokerage guidelines and brand knowledge
- `/workflows/[id]` — customer-facing enquiry progress and revisions

## Demo imagery

Generic property illustrations are reused as visual placeholders. Before a real client deployment, replace them with licensed, listing-specific images and connect account authentication and production integrations as required.
