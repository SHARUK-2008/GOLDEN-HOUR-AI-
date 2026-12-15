import 'dart:typed_data';

class PlatformAudioPlayer {
  Future<bool> playWavBytes(
    Uint8List bytes, {
    void Function()? onComplete,
  }) async {
    return false;
  }

  void stop() {}
}
