from pymongo import MongoClient

SECRET_KEY = 'mysecret1'

client = MongoClient("mongodb://localhost:27017/")
db = client.bizDB