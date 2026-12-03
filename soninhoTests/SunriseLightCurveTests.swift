//
//  SunriseLightCurveTests.swift
//  soninhoTests
//
//  Pins the bedside sunrise light: the ramp starts exactly N minutes before
//  the alarm, colour walks black → red → orange → warm white without going
//  backwards, brightness rises monotonically from the dim waiting level to
//  full at the alarm, and the plan picks tonight's alarm with the light on.
//

import Foundation
import Testing
@testable import soninho

// MARK: - Curve
struct SunriseLightCurveTests {

    private let alarm = Date(timeIntervalSince1970: 1_760_000_000)

    @Test func progressIsZeroBeforeRampAndOneAtAlarm() {
        let twenty = 20
        #expect(SunriseLightCurve.progress(at: alarm.addingTimeInterval(-3600), alarmDate: alarm, durationMinutes: twenty) == 0)
        #expect(SunriseLightCurve.progress(at: alarm.addingTimeInterval(-20 * 60), alarmDate: alarm, durationMinutes: twenty) == 0)
        #expect(abs(SunriseLightCurve.progress(at: alarm.addingTimeInterval(-10 * 60), alarmDate: alarm, durationMinutes: twenty) - 0.5) < 1e-9)
        #expect(SunriseLightCurve.progress(at: alarm, alarmDate: alarm, durationMinutes: twenty) == 1)
        #expect(SunriseLightCurve.progress(at: alarm.addingTimeInterval(600), alarmDate: alarm, durationMinutes: twenty) == 1)
    }

    @Test func rampStartMatchesConfiguredDuration() {
        for minutes in SunriseLightCurve.durationOptions {
            let start = SunriseLightCurve.rampStart(alarmDate: alarm, durationMinutes: minutes)
            #expect(alarm.timeIntervalSince(start) == TimeInterval(minutes * 60))
        }
    }

    @Test func waitingIsDarkAndDim() {
        let state = SunriseLightCurve.state(progress: 0)
        #expect(state.color == SunriseLightCurve.RGB(red: 0, green: 0, blue: 0))
        #expect(state.brightness == SunriseLightCurve.waitingBrightness)
    }

    @Test func fullLightIsWarmWhiteAtFullBrightness() {
        let state = SunriseLightCurve.state(progress: 1)
        #expect(state.brightness == 1)
        #expect(state.color.red == 1)
        #expect(state.color.green > 0.9)
        // Warm, not neutral: blue stays below red and green.
        #expect(state.color.blue < state.color.green)
        #expect(state.color.blue > 0.7)
    }

    @Test func brightnessRisesMonotonically() {
        var previous = -1.0
        for step in 0...100 {
            let value = SunriseLightCurve.brightness(at: Double(step) / 100)
            #expect(value >= previous)
            #expect((0...1).contains(value))
            previous = value
        }
    }

    @Test func brightnessIsConvexSoTheStartStaysGentle() {
        // Halfway through, the screen is well below half brightness — a linear
        // ramp would flood the room long before the alarm.
        #expect(SunriseLightCurve.brightness(at: 0.5) < 0.3)
        #expect(SunriseLightCurve.brightness(at: 0.9) > 0.75)
    }

    @Test func colourLuminanceNeverGoesBackwards() {
        var previous = -1.0
        for step in 0...200 {
            let luminance = SunriseLightCurve.color(at: Double(step) / 200).luminance
            #expect(luminance >= previous - 1e-9)
            previous = luminance
        }
    }

    @Test func redLeadsInTheEarlyRamp() {
        // Dawn starts red: early on, red dominates green and blue clearly.
        for progress in [0.1, 0.2, 0.3, 0.4] {
            let color = SunriseLightCurve.color(at: progress)
            #expect(color.red > color.green * 3)
            #expect(color.red > color.blue * 3)
        }
        // Mid-ramp is orange: green has joined, blue still low.
        let orange = SunriseLightCurve.color(at: 0.65)
        #expect(orange.red == 1)
        #expect(orange.green > 0.3 && orange.green < 0.6)
        #expect(orange.blue < 0.2)
    }

    @Test func outOfRangeProgressIsClamped() {
        #expect(SunriseLightCurve.state(progress: -2) == SunriseLightCurve.state(progress: 0))
        #expect(SunriseLightCurve.state(progress: 7) == SunriseLightCurve.state(progress: 1))
    }
}

// MARK: - Plan
struct BedsideSunrisePlanTests {

    private let calendar = Calendar.current

    private func time(_ hour: Int, _ minute: Int) -> Date {
        calendar.date(bySettingHour: hour, minute: minute, second: 0, of: Date()) ?? Date()
    }

    private func evening() -> Date {
        // 22:00 of a fixed day, so "tomorrow 06:30" is 8.5 h away.
        let day = Date(timeIntervalSince1970: 1_760_000_000)
        return calendar.date(bySettingHour: 22, minute: 0, second: 0, of: day) ?? day
    }

    @Test func picksNearestAlarmWithLightOn() {
        let early = AlarmModel(time: time(6, 30), repeatDays: [], sunriseLightMinutes: 20)
        let late = AlarmModel(time: time(7, 30), repeatDays: [], sunriseLightMinutes: 30)
        let plan = BedsideSunrisePlan.next(from: [late, early], now: evening())
        #expect(plan?.alarmId == early.id)
        #expect(plan?.durationMinutes == 20)
        if let plan {
            #expect(plan.alarmDate.timeIntervalSince(plan.rampStart) == 20 * 60)
        }
    }

    @Test func skipsAlarmsWithLightOffOrDisabled() {
        let lightOff = AlarmModel(time: time(6, 0), repeatDays: [], sunriseLightMinutes: 0)
        let disabled = AlarmModel(time: time(6, 15), isEnabled: false, repeatDays: [], sunriseLightMinutes: 20)
        let target = AlarmModel(time: time(7, 0), repeatDays: [], sunriseLightMinutes: 10)
        let plan = BedsideSunrisePlan.next(from: [lightOff, disabled, target], now: evening())
        #expect(plan?.alarmId == target.id)
        #expect(BedsideSunrisePlan.next(from: [lightOff, disabled], now: evening()) == nil)
        #expect(BedsideSunrisePlan.nextEnabledAlarm(from: [lightOff, disabled], now: evening())?.id == lightOff.id)
    }

    @Test func oldAlarmsDecodeWithTheDefaultLight() throws {
        // An alarm saved before the light existed has no sunriseLightMinutes key.
        let saved = AlarmModel(time: time(6, 30))
        var json = try #require(try JSONSerialization.jsonObject(with: JSONEncoder().encode(saved)) as? [String: Any])
        json.removeValue(forKey: "sunriseLightMinutes")
        let data = try JSONSerialization.data(withJSONObject: json)
        let decoded = try JSONDecoder().decode(AlarmModel.self, from: data)
        #expect(decoded.sunriseLightMinutes == SunriseLightCurve.defaultDurationMinutes)
    }
}
