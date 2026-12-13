from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import appointments
from routers import patients

from routers import ai_requests
from routers import medications
from routers import prescriptions
from routers import pharmacy
from routers import symptom_check
from routers import visit_summaries

app = FastAPI(title="CareFlow API")
app.include_router(appointments.router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(patients.router)


@app.get("/health")
def health_check():
    return {"status": "ok"}


app.include_router(ai_requests.router)
app.include_router(medications.router)
app.include_router(prescriptions.router)
app.include_router(pharmacy.router)
app.include_router(symptom_check.router)
app.include_router(visit_summaries.router)
