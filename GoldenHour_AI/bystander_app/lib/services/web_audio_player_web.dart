import 'dart:convert';
import 'dart:js_interop';
import 'dart:typed_data';

// ignore: depend_on_referenced_packages
import 'package:web/web.dart' as web;

class PlatformAudioPlayer {
  web.HTMLAudioElement? _audio;

  Future<bool> playWavBytes(
    Uint8List bytes, {
    void Function()? onComplete,
  }) async {
    stop();
    final dataUri = 'data:audio/wav;base64,${base64Encode(bytes)}';
    final audio = web.HTMLAudioElement()..src = dataUri;
    _audio = audio;

    audio.onEnded.listen((_) {
      onComplete?.call();
    });

    await audio.play().toDart;
    return true;
  }

  void stop() {
    _audio?.pause();
    _audio?.currentTime = 0;
    _audio = null;
  }
}
