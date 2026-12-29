"""AWS Lambda entry point for the FastAPI application."""

from mangum import Mangum

from claimpaw.api.app import app

handler = Mangum(app)
