from fastapi import FastAPI, HTTPException

app = FastAPI()


@app.get('/')
async def hello():
    return {'message': "Hello"}
