import { useEffect, useRef, useState } from "react";

// The video call of a class (R9), using the Jitsi Meet IFrame API.
// Jitsi gives us video, audio, screen sharing and the in-room chat.

function loadJitsiScript(domain) {
  if (window.JitsiMeetExternalAPI) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = `https://${domain}/external_api.js`;
    script.onload = resolve;
    script.onerror = () => {
      script.remove(); // so that "Join" can try again
      reject(new Error("Could not reach the video server. Check your internet connection."));
    };
    document.body.appendChild(script);
  });
}

export default function JitsiMeeting({ room, subject, onLeave }) {
  const container = useRef(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let meeting = null;
    let closed = false; // the page was left while the script was still loading

    loadJitsiScript(room.domain)
      .then(() => {
        if (closed) return;
        meeting = new window.JitsiMeetExternalAPI(room.domain, {
          roomName: room.room_name,
          parentNode: container.current,
          width: "100%",
          height: 540,
          userInfo: { displayName: room.display_name },
          configOverwrite: { subject: subject, prejoinPageEnabled: true },
        });
        meeting.addListener("readyToClose", onLeave); // the user pressed "hang up"
      })
      .catch((err) => setError(err.message));

    return () => {
      closed = true;
      if (meeting) meeting.dispose();
    };
  }, [room, subject, onLeave]);

  if (error) return <div className="tn-alert is-error">{error}</div>;
  return <div ref={container} />;
}
