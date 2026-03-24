import axios from "axios";

const API = axios.create({
  baseURL: "http://localhost:8000",
});

export async function sendMessage(message) {
  const response = await API.post("/chat", { message });
  return response.data;
}

export async function resetSession() {
  const response = await API.post("/reset");
  return response.data;
}
