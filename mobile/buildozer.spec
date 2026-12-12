[app]
title = Delta
package.name = delta
package.domain = org.delta
source.dir = .
source.include_exts = py,png,jpg,ttf,json
version = 1.0
requirements = python3,kivy==2.3.1,plyer,requests,pyjnius,android,urllib3,chardet,idna,certifi
orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/icone.png

android.permissions = RECORD_AUDIO,INTERNET,ACCESS_COARSE_LOCATION,ACCESS_FINE_LOCATION,VIBRATE,POST_NOTIFICATIONS,CAMERA,READ_CONTACTS,CALL_PHONE
android.api = 33
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.allow_backup = True

[buildozer]
log_level = 2
warn_on_root = 1
