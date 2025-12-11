from flask import Blueprint, request, make_response, jsonify
from bson import ObjectId, json_util
import json
from bson.errors import InvalidId
from decorators import jwt_required

import globals

businesses = globals.db.biz

businesses_bp = Blueprint("businesses_bp", __name__)


@businesses_bp.route('/', methods=['GET'])
def showBusinesses():
    return jsonify({"message": "Welcome to Coffee mart"})


@businesses_bp.route('/businesses', methods=['GET'])
def getAllBusiness():
    data_to_return = []

    page_num = request.args.get('pn', default=1, type=int)
    page_size = request.args.get('ps', default=10, type=int)
    page_start = (page_num - 1) * page_size

    try:
        businesses_cursor = businesses.find().skip(page_start).limit(page_size)

        for business in businesses_cursor:
            business['_id'] = str(business['_id'])

            data_to_return.append(business)

        return make_response(json.loads(json_util.dumps(data_to_return)), 200)

    except ConnectionError:
        return make_response(jsonify({"error": "No mongodb connection"}), 500)
    except Exception as e:
        return make_response(jsonify({"error": "No mongodb connection", "details": str(e)}), 500)
# ----------------------------------

@businesses_bp.route('/businesses/<string:biz_id>', methods=['GET'])
def getOneBusiness(biz_id):
    try:
        oid = ObjectId(biz_id)
    except InvalidId:
        return make_response(jsonify({"error": "invalid business id"}), 400)

    biz = businesses.find_one({"_id": oid})

    if biz is None:
        return make_response(jsonify({"error": "Business not found"}), 404)

    biz["_id"] = str(biz["_id"])
    for review in biz.get("reviews", []):
        # you probably meant to stringify the review's own _id, not the business _id
        if "_id" in review:
            review["_id"] = str(review["_id"])

    return make_response(jsonify(biz), 200)
# ----------------------------------------------------------------------------
# Post method

@businesses_bp.route('/businesses', methods=['POST'])
def addBusiness():
    data = request.form

    if data and "name" in data and "town" and "rating" in data:
        new_business = {
            "name": data.get("name"),
            "town": data.get("town"),
            "rating": data.get("rating", 0),
            "reviews": []
        }
        results = businesses.insert_one(new_business)
        new_business_id = str(results.inserted_id)
        new_business_link = f"http://127.0.0.1:5000/businesses/{new_business_id}"
        return make_response(jsonify({"URL": new_business_link}), 200)
    else:
        return make_response(jsonify({"Error": "Missing data"}), 404)

# ----------------------------Update method --------------------------------

@businesses_bp.route('/businesses/<string:biz_id>', methods=['PUT'])
def updateBusiness(biz_id):
    data = request.form

    update_field = {}

    if data.get("name"):
        update_field["name"] = data.get("name")
    if data.get("town"):
        update_field["town"] = data.get("town")
    if data.get("rating"):
        update_field["rating"] = data.get("rating")

    if not update_field:
        return make_response(jsonify({"error": "No valid data passed"}), 404)

    results = businesses.update_one(
        {"_id": ObjectId(biz_id)},
        {"$set": update_field}
    )

    if results.modified_count == 1:
        updated_Business_link = f"http://127.0.0.1:5000/businesses/{biz_id}"
        return make_response(jsonify(updated_Business_link), 200)
    else:
        return make_response(jsonify({"message": "No changes made"}), 201)


@businesses_bp.route('/businesses/<string:biz_id>', methods=['DELETE'])
def deleteBusiness(biz_id):
    results = businesses.delete_one({"_id": ObjectId(biz_id)})

    if results.deleted_count == 1:
        return make_response(jsonify({"Message": "Business deleted"}), 200)
    else:
        return make_response(jsonify({"Error": "No business ID found"}), 404)

# ----------------------------Enchancement --------------------------------


@businesses_bp.get("/dashboard/stats")
def dashboard_stats():
    total_businesses = businesses.count_documents({})

    # Average rating (rating is stored as string in your screenshot)
    ratings = []
    for b in businesses.find({}, {"rating": 1}):
        r = b.get("rating")
        try:
            ratings.append(float(r))
        except (TypeError, ValueError):
            pass

    avg_rating = sum(ratings) / len(ratings) if ratings else 0

    # Simple example of "active users" = distinct reviewers
    usernames = set()
    for b in businesses.find({}, {"reviews": 1}):
        for r in b.get("reviews", []):
            u = r.get("username")
            if u:
                usernames.add(u)
    active_users = len(usernames)

    stats = {
        "totalBusinesses": total_businesses,
        "activeUsers": active_users,
        "pendingApprovals": 3,
        "averageRating": avg_rating,
    }

    return jsonify(stats)


@businesses_bp.get("/activity/recent")
def recent_activity():
    activity = []

    # Fetch businesses with real data
    # Make sure `businesses` is the actual Mongo collection: db["biz"]
    for b in businesses.find({}, {"name": 1, "reviews": 1}).sort("_id", -1):
        name = b.get("name") or "Unknown Business"

        for r in b.get("reviews", []):
            activity.append({
                "action": "Review",
                "entityName": name,              # this now shows the real business name from Mongo
                "entityType": "Business",
                "user": r.get("username", "Unknown"),
                "time": "Just now",              # until we add timestamps
                "status": "Success",
                "review": r.get("review") or r.get("comment", ""),
                "rating": r.get("star")
            })

    # Reverse order (newest first) and LIMIT to 5
    activity = activity[::-1][:5]

    return jsonify(activity)
