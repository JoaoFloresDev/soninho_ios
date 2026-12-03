#!/bin/zsh
# Builds and runs the sleep-engine harness against the app's REAL engine files.
set -e
cd "$(dirname "$0")"
APP=../../../soninho
TESTS=../../../soninhoTests
sed '/@testable import soninho/d' $TESTS/SyntheticNight.swift > /tmp/SyntheticNight.swift
DEVELOPER_DIR="/Applications/Xcode 2.app/Contents/Developer" xcrun swiftc -O -parse-as-library -o /tmp/sleep-engine \
  $APP/Data/Services/SleepStagingEngine.swift \
  $APP/Data/Services/MovementFeatureExtractor.swift \
  $APP/Data/Services/SleepQualityScorer.swift \
  $APP/Data/Models/SleepRecord.swift \
  $APP/Data/Models/SleepDataReliability.swift \
  $APP/Data/Models/SleepBand.swift \
  $APP/Core/Extensions/Collection+Extensions.swift \
  /tmp/SyntheticNight.swift Stubs.swift Main.swift
/tmp/sleep-engine
