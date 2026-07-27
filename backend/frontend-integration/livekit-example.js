/**
 * Exemplo para o front após carregar o SDK browser do LiveKit.
 * npm: livekit-client
 */
async function connectKeliLive(liveId, LivekitClient) {
  const join = await window.KeliAPI.joinLive(liveId);
  const room = new LivekitClient.Room({ adaptiveStream: true, dynacast: true });
  await room.connect(join.server_url, join.token);

  // A cliente nunca recebe permissão de câmera pelo backend.
  if (join.can_publish_microphone) {
    await room.localParticipant.setMicrophoneEnabled(true);
  }

  room.on(LivekitClient.RoomEvent.TrackSubscribed, (track) => {
    const element = track.attach();
    document.querySelector('#livePlayer').appendChild(element);
  });

  return room;
}

window.connectKeliLive = connectKeliLive;
