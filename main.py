import os
from typing import List
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from bson import ObjectId

from database import db, create_document, get_documents
from schemas import Signal

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"message": "Hello from FastAPI Backend!"}

@app.get("/api/hello")
def hello():
    return {"message": "Hello from the backend API!"}

@app.get("/test")
def test_database():
    """Test endpoint to check if database is available and accessible"""
    response = {
        "backend": "✅ Running",
        "database": "❌ Not Available",
        "database_url": None,
        "database_name": None,
        "connection_status": "Not Connected",
        "collections": []
    }
    
    try:
        if db is not None:
            response["database"] = "✅ Available"
            response["database_url"] = "✅ Configured"
            response["database_name"] = db.name if hasattr(db, 'name') else "✅ Connected"
            response["connection_status"] = "Connected"
            try:
                collections = db.list_collection_names()
                response["collections"] = collections[:10]
                response["database"] = "✅ Connected & Working"
            except Exception as e:
                response["database"] = f"⚠️  Connected but Error: {str(e)[:50]}"
        else:
            response["database"] = "⚠️  Available but not initialized"
            
    except Exception as e:
        response["database"] = f"❌ Error: {str(e)[:50]}"
    
    response["database_url"] = "✅ Set" if os.getenv("DATABASE_URL") else "❌ Not Set"
    response["database_name"] = "✅ Set" if os.getenv("DATABASE_NAME") else "❌ Not Set"
    
    return response

# Utility to convert ObjectId to string for JSON
class SignalOut(BaseModel):
    id: str
    symbol: str
    type: str
    entry: float
    targets: List[float] | None = []
    stop: float | None = None
    time: str


def serialize_signal(doc) -> SignalOut:
    return SignalOut(
        id=str(doc.get("_id")),
        symbol=doc.get("symbol"),
        type=doc.get("type"),
        entry=float(doc.get("entry")),
        targets=[float(t) for t in (doc.get("targets") or [])],
        stop=(float(doc.get("stop")) if doc.get("stop") is not None else None),
        time=(doc.get("time").isoformat() if doc.get("time") else "")
    )


@app.get("/signals", response_model=List[SignalOut])
def list_signals():
    """Return recent signals. Falls back to curated demo signals if DB empty."""
    try:
        docs = []
        if db is not None:
            docs = get_documents("signal", {}, limit=12)
        if not docs:
            # Demo data when no DB or empty collection
            from datetime import datetime, timedelta
            now = datetime.utcnow()
            demo = [
                {"symbol": "BTCUSDT", "type": "buy", "entry": 67123.5, "targets": [67500, 68200, 69500], "stop": 65900, "time": now},
                {"symbol": "ETHUSDT", "type": "sell", "entry": 3240.2, "targets": [3180, 3100], "stop": 3310, "time": now},
                {"symbol": "SOLUSDT", "type": "buy", "entry": 158.4, "targets": [162, 168, 175], "stop": 151, "time": now},
                {"symbol": "XRPUSDT", "type": "sell", "entry": 0.62, "targets": [0.60, 0.58], "stop": 0.64, "time": now},
                {"symbol": "BNBUSDT", "type": "buy", "entry": 592.7, "targets": [605, 618, 630], "stop": 575, "time": now},
                {"symbol": "DOGEUSDT", "type": "buy", "entry": 0.148, "targets": [0.152, 0.158], "stop": 0.142, "time": now},
            ]
            return [serialize_signal(d) for d in demo]
        return [serialize_signal(d) for d in docs]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/signals", response_model=dict)
def create_signal(signal: Signal):
    """Create a new signal in the database"""
    if db is None:
        raise HTTPException(status_code=503, detail="Database not configured")
    try:
        inserted_id = create_document("signal", signal)
        return {"id": inserted_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
