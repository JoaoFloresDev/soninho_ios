//
//  SleepTrackerCards.swift
//  soninho
//
//  Small cards of the Sleep tab, split out of SleepTrackerView.swift to keep
//  it under the 600-line limit.
//

import SwiftUI

// MARK: - Step Card
struct StepCard: View {
    let number: Int
    let icon: String
    let title: String
    let description: String
    let color: Color

    var body: some View {
        HStack(spacing: 14) {
            // Number badge
            ZStack {
                Circle()
                    .fill(color.opacity(0.15))
                    .frame(width: 40, height: 40)

                Image(systemName: icon)
                    .font(.system(size: 18))
                    .foregroundStyle(color)
            }

            VStack(alignment: .leading, spacing: 3) {
                Text(title)
                    .font(AppFonts.subheadline())
                    .fontWeight(.semibold)
                    .foregroundStyle(AppColors.textPrimary)

                Text(description)
                    .font(AppFonts.caption())
                    .foregroundStyle(AppColors.textSecondary)
                    .fixedSize(horizontal: false, vertical: true)
            }

            Spacer(minLength: 0)
        }
        .padding(14)
        .glassSurface(cornerRadius: 14)
    }
}

// MARK: - Band Pill
struct BandPill: View {
    let band: SleepBand

    var body: some View {
        HStack(spacing: 6) {
            Circle()
                .fill(band.color)
                .frame(width: 8, height: 8)

            Text(band.localizedName)
                .font(AppFonts.caption2())
                .foregroundStyle(AppColors.textSecondary)
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 6)
        .glassCapsule(tint: band.color.opacity(0.22))
    }
}
