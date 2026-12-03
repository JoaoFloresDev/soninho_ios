//
//  SleepDetailView.swift
//  soninho
//
//  One tracked night: the analysis card and the delete action. Split out of
//  StatisticsView.swift to keep both files under the 600-line limit.
//

import SwiftUI

// MARK: - Sleep Detail View
struct SleepDetailView: View {
    // MARK: - Properties
    let record: SleepRecord
    @Environment(\.dismiss) private var dismiss
    @State private var showingDeleteConfirmation = false

    // MARK: - View Body
    var body: some View {
        ZStack {
            GlassBackdrop()

            ScrollView {
                VStack(spacing: 24) {
                    SleepAnalysisCard(record: record)

                    // Delete button
                    Button {
                        showingDeleteConfirmation = true
                    } label: {
                        HStack(spacing: 8) {
                            Image(systemName: "trash")
                            Text(String(localized: "stats_delete_record"))
                        }
                        .font(AppFonts.subheadline())
                        .foregroundStyle(AppColors.error)
                        .frame(maxWidth: .infinity)
                        .frame(minHeight: 48)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .glassSurface(cornerRadius: 12, tint: AppColors.error.opacity(0.25), interactive: true)
                }
                .padding(.horizontal, AppSpacing.screenHorizontal)
                .padding(.bottom, AppSpacing.lg)
            }
            .softScrollEdge()
        }
        .navigationTitle(record.startTime.mediumDateString)
        .navigationBarTitleDisplayMode(.inline)
        .confirmationDialog(
            String(localized: "stats_delete_title"),
            isPresented: $showingDeleteConfirmation,
            titleVisibility: .visible
        ) {
            Button(String(localized: "stats_delete_confirm"), role: .destructive) {
                StorageService.shared.deleteSleepRecord(record)
                dismiss()
            }
            Button(String(localized: "stats_delete_cancel"), role: .cancel) {}
        } message: {
            Text(String(localized: "stats_delete_message"))
        }
    }
}