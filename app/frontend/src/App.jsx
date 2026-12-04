import { useEffect, useState } from "react";

export default function App() {
  const [health, setHealth] = useState(null);

  useEffect(() => {
    fetch("/api/health")
      .then((res) => res.json())
      .then(setHealth)
      .catch(() => setHealth({ status: "offline" }));
  }, []);

  return (
    <main style={{ fontFamily: "system-ui, sans-serif", padding: "2rem" }}>
      <h1>Reviewer Prioritization Assistant (BDD100K)</h1>
      <p>Khung giao diện React + Vite cho Thành viên 4 đã sẵn sàng.</p>
      <p>
        Trạng thái Backend:{" "}
        <strong>{health ? health.status : "đang kiểm tra..."}</strong>
      </p>
    </main>
  );
}
