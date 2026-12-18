package com.goldenhourai.bystander_app

import android.content.Context
import android.content.Intent
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.net.Uri
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.EventChannel
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private val sensorChannelName = "com.goldenhourai.bystander_app/sensors"
    private val smsChannelName = "com.goldenhourai.bystander_app/sms"

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)

        EventChannel(flutterEngine.dartExecutor.binaryMessenger, sensorChannelName)
            .setStreamHandler(object : EventChannel.StreamHandler, SensorEventListener {
                private var sink: EventChannel.EventSink? = null
                private var sensorManager: SensorManager? = null
                private var ax = 0.0
                private var ay = 0.0
                private var az = 9.81
                private var gx = 0.0
                private var gy = 0.0
                private var gz = 0.0

                override fun onListen(arguments: Any?, events: EventChannel.EventSink?) {
                    sink = events
                    sensorManager = getSystemService(Context.SENSOR_SERVICE) as SensorManager
                    sensorManager?.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)?.let {
                        sensorManager?.registerListener(this, it, SensorManager.SENSOR_DELAY_UI)
                    }
                    sensorManager?.getDefaultSensor(Sensor.TYPE_GYROSCOPE)?.let {
                        sensorManager?.registerListener(this, it, SensorManager.SENSOR_DELAY_UI)
                    }
                }

                override fun onCancel(arguments: Any?) {
                    sensorManager?.unregisterListener(this)
                    sink = null
                }

                override fun onSensorChanged(event: SensorEvent?) {
                    if (event == null) return
                    when (event.sensor.type) {
                        Sensor.TYPE_ACCELEROMETER -> {
                            ax = event.values[0].toDouble()
                            ay = event.values[1].toDouble()
                            az = event.values[2].toDouble()
                        }
                        Sensor.TYPE_GYROSCOPE -> {
                            gx = event.values[0].toDouble()
                            gy = event.values[1].toDouble()
                            gz = event.values[2].toDouble()
                        }
                    }
                    sink?.success(
                        mapOf(
                            "ax" to ax,
                            "ay" to ay,
                            "az" to az,
                            "gx" to gx,
                            "gy" to gy,
                            "gz" to gz
                        )
                    )
                }

                override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) {}
            })

        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, smsChannelName)
            .setMethodCallHandler { call, result ->
                if (call.method == "sendSms") {
                    val phones = call.argument<String>("phones") ?: ""
                    val body = call.argument<String>("body") ?: ""
                    try {
                        val intent = Intent(Intent.ACTION_SENDTO).apply {
                            data = Uri.parse("smsto:$phones")
                            putExtra("sms_body", body)
                        }
                        startActivity(intent)
                        result.success(true)
                    } catch (e: Exception) {
                        result.error("SMS_FAILED", e.message, null)
                    }
                } else {
                    result.notImplemented()
                }
            }
    }
}
