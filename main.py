from fastapi import FastAPI, HTTPException, Depends, status
from sqlalchemy.orm import Session
from pydantic import HttpUrl, BaseModel
from fastapi.responses import RedirectResponse
from database import Base, engine, SessionLocal
from models import URL
import string, random

app = FastAPI()

Base.metadata.create_all(bind=engine)


# Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Pydantic model for cleaner validation
class URLRequest(BaseModel):
    url: HttpUrl  # ensures valid URL format
        
#Base62 generator for short IDs
def generate_short_id(length=6):
    chars = string.ascii_letters + string.digits
    return ''.join(random.choices(chars, k=length))

#POST request to create a new URL
@app.post("/shorten", status_code=status.HTTP_201_CREATED)
def shorten_url(request: URLRequest, db: Session = Depends(get_db)):
    try:
        # Generate unique short ID
        short_id = generate_short_id()
        #Check if the short ID is already in the database
        while db.query(URL).filter(URL.short_id == short_id).first():
            short_id = generate_short_id()

        # Create DB record
        new_url = URL(short_id=short_id, original_url=str(request.url), is_active=True)
        #Add the new URL to the database
        db.add(new_url)
        #Commit the changes to the database
        db.commit()
        #Refresh the new URL object
        db.refresh(new_url)

        #Return the short URL
        return {
            "success": True,
            "message": "Short URL created successfully.",
            "data": {
                "short_url": f"http://localhost:8000/{short_id}",
                "original_url": request.url
            }
        }

    except Exception as e:
        #Rollback the changes to the database
        db.rollback()
        #Raise an error
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to shorten URL: {str(e)}"
        )

#GET request to redirect to the original URL
@app.get("/{short_id}")
def redirect_to_url(short_id: str, db: Session = Depends(get_db)):
    #Check if the short ID is in the database
    url = db.query(URL).filter(URL.short_id == short_id).first()
    if not url:
        raise HTTPException(status_code=404, detail="URL not found")
    #Increment the click count
    url.clicks += 1
    #Commit the changes to the database
    db.commit()
    #Redirect to the original URL
    return RedirectResponse(url.original_url)