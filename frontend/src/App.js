import React, { useEffect, useState } from "react";

function App() {
  const [buildings, setBuildings] = useState({});
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [route, setRoute] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetch("http://127.0.0.1:5000/buildings")
      .then(res => res.json())
      .then(data => {
        // The backend returns { count: X, data: { B1: {...}, B2: {...} } }
        setBuildings(data.data || {});
      })
      .catch(err => console.error("Error fetching buildings:", err));
  }, []);

  const findPath = () => {
    if (!start || !end) {
      alert("Please select both a start and an end location!");
      return;
    }
    setLoading(true);
    // Use the GET /shortest-path API implemented in the new backend
    fetch(`http://127.0.0.1:5000/shortest-path?start=${start}&end=${end}`)
      .then(res => res.json())
      .then(data => {
        setRoute(data);
        setLoading(false);
      })
      .catch(err => {
        console.error("Error finding path:", err);
        setLoading(false);
      });
  };

  return (
    <div style={{ padding: "20px", fontFamily: "Arial", maxWidth: "800px", margin: "0 auto" }}>
      <h1 style={{ color: "#2c3e50" }}>Smart Campus Navigator</h1>

      <div style={{ display: "flex", gap: "20px", marginTop: "20px" }}>
        <div style={{ flex: 1 }}>
          <h3>Find Route</h3>

          <div style={{ marginBottom: "15px" }}>
            <label style={{ display: "block", marginBottom: "5px" }}>Start Location:</label>
            <select style={{ width: "100%", padding: "8px" }} onChange={e => setStart(e.target.value)} value={start}>
              <option value="">Select Start</option>
              {Object.keys(buildings).map(key => (
                <option key={key} value={key}>
                  {buildings[key].name} ({buildings[key].type})
                </option>
              ))}
            </select>
          </div>

          <div style={{ marginBottom: "15px" }}>
            <label style={{ display: "block", marginBottom: "5px" }}>End Location:</label>
            <select style={{ width: "100%", padding: "8px" }} onChange={e => setEnd(e.target.value)} value={end}>
              <option value="">Select End</option>
              {Object.keys(buildings).map(key => (
                <option key={key} value={key}>
                  {buildings[key].name} ({buildings[key].type})
                </option>
              ))}
            </select>
          </div>

          <button 
            style={{ padding: "10px 20px", backgroundColor: "#3498db", color: "white", border: "none", borderRadius: "4px", cursor: "pointer" }}
            onClick={findPath}
            disabled={loading}
          >
            {loading ? "Calculating..." : "Find Shortest Path"}
          </button>
        </div>

        <div style={{ flex: 1, backgroundColor: "#f9f9f9", padding: "15px", borderRadius: "8px" }}>
          <h3>Navigation Instructions</h3>
          
          {route && route.error ? (
            <p style={{ color: "red" }}>{route.error}</p>
          ) : route && route.path ? (
            <div>
              <p><strong>Distance Metric:</strong> {route.cost_metric}</p>
              <p><strong>Est. Time:</strong> {route.estimated_walking_time_mins} mins</p>
              
              <h4>Steps:</h4>
              <ul style={{ paddingLeft: "20px", lineHeight: "1.6" }}>
                {route.steps.map((step, idx) => (
                  <li key={idx}>{step.instruction}</li>
                ))}
              </ul>
            </div>
          ) : (
            <p style={{ color: "#7f8c8d" }}>Select points and click 'Find Path' to see directions.</p>
          )}
        </div>
      </div>
    </div>
  );
}

export default App;
