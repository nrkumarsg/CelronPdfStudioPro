const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("celronDesktop", {
  pickFile: () => ipcRenderer.invoke("desktop:pick-file"),
});