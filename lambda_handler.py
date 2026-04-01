"""AWS Lambda handler for Second Brain API."""
from mangum import Mangum
from src.db import init_db
from src.api.app import app

# Initialize database tables on cold start
init_db()

# Mangum adapter converts API Gateway events to ASGI
# api_gateway_base_path strips the stage prefix (/prod)
handler = Mangum(app, lifespan="off", api_gateway_base_path="/prod")
