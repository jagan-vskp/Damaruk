const { contextBridge } = require("electron");

contextBridge.exposeInMainWorld("damaruk", {
  apiBase: process.env.DAMARUK_API_URL || "http://127.0.0.1:8000",
});
