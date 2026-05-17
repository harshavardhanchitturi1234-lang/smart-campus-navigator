import json
import heapq
from flask import Flask,request,jsonify
from flask_cors import CORS

app=Flask(__name__)
CORS(app)

def shortest_path(graph,start,end):
    pq=[(0,start,[start])]
    visited=set()

    while pq:
        dist,node,path=heapq.heappop(pq)

        if node==end:
            return path

        if node in visited:
            continue

        visited.add(node)

        for n,w in graph.get(node,{}).items():
            if n not in visited:
                heapq.heappush(pq,(dist+w,n,path+[n]))

    return []

with open("campus.json") as f:
    data=json.load(f)

@app.route("/buildings")
def buildings():
    return jsonify(list(data["graph"].keys()))

@app.route("/path",methods=["POST"])
def path():
    s=request.json["start"]
    e=request.json["end"]
    route=shortest_path(data["graph"],s,e)
    return jsonify({"route":route})

if __name__=="__main__":
    app.run()
