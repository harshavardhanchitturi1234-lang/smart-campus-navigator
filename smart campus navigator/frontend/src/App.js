import React, { useEffect, useState } from "react";

function App() {
  const [buildings, setBuildings] = useState([]);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [route, setRoute] = useState([]);

  // Fetch buildings list
  useEffect(() => {
    fetch("http://127.0.0.1:5000/buildings")
      .then(res => res.json())
      .then(data => setBuildings(data))
      .catch(err => console.error(err));
  }, []);

  // Get shortest path
  const findPath = () => {
    fetch("http://127.0.0.1:5000/path", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        start: start,
        end: end
      })
    })
      .then(res => res.json())
      .then(data => setRoute(data.route))
      .catch(err => console.error(err));
  };

  return (
    <div style={{ padding: "20px", fontFamily: "Arial" }}>
      <h1>Smart Campus Navigator</h1>

      <h3>Available Buildings</h3>
      <ul>
        {buildings.map(b => (
          <li key={b}>{b}</li>
        ))}
      </ul>

      <h3>Find Shortest Path</h3>

      <select onChange={e => setStart(e.target.value)}>
        <option value="">Select Start</option>
        {buildings.map(b => (
          <option key={b} value={b}>{b}</option>
        ))}
      </select>

      <select onChange={e => setEnd(e.target.value)} style={{ marginLeft: "10px" }}>
        <option value="">Select End</option>
        {buildings.map(b => (
          <option key={b} value={b}>{b}</option>
        ))}
      </select>

      <button onClick={findPath} style={{ marginLeft: "10px" }}>
        Find Path
      </button>

      {route.length > 0 && (
        <>
          <h3>Shortest Path</h3>
          <p>{route.join(" → ")}</p>
        </>
      )}
    </div>
  );
}

export default App;
