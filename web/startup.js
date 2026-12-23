// Makes the published site start faster and keeps the camera running.
// Loaded after Flet's python.js and before Flutter.

// Flutter's camera plugin makes an object URL for every picture and never frees
// it, so memory fills up until the camera stops. Free each one after its use.
{
  const createObjectURL = URL.createObjectURL.bind(URL);
  URL.createObjectURL = (object) => {
    const url = createObjectURL(object);
    if (object instanceof Blob && object.type.startsWith("image/")) {
      setTimeout(() => URL.revokeObjectURL(url), 10_000);
    }
    return url;
  };
}

// Flet starts Python only after Flutter is ready. Start it at once instead, so
// both load side by side, and hand the running worker over when Flet asks.
{
  const NativeWorker = window.Worker;
  const early = new NativeWorker(new URL("python-worker.js", document.baseURI), { type: "module" });
  const missed = [];
  const remember = (event) => missed.push(event);
  early.addEventListener("message", remember);
  early.postMessage({
    pyodideUrl: flet.pyodideUrl,
    args: {},
    documentUrl: document.URL,
    appPackageUrl: flet.appPackageUrl,
    micropipIncludePre: flet.micropipIncludePre,
    pythonModuleName: flet.pythonModuleName,
  });

  window.Worker = function (url, options) {
    if (!String(url).endsWith("python-worker.js")) return new NativeWorker(url, options);
    window.Worker = NativeWorker; // only the first request gets the early worker
    early.postMessage = () => {
      // Flet's first message holds the settings, which were already sent.
      delete early.postMessage;
      early.removeEventListener("message", remember);
      missed.forEach((event) => early.onmessage(event));
    };
    return early;
  };
}

// Show the splash until Python has drawn the first screen.
{
  const connect = window.jsConnect;
  window.jsConnect = async (...args) => {
    try {
      return await connect(...args);
    } finally {
      setTimeout(() => {
        const splash = document.getElementById("splash");
        splash?.classList.add("done");
        setTimeout(() => splash?.remove(), 500);
      }, 400);
    }
  };
}
