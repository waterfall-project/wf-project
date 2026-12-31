// Written by `make generate-client` from the examples of the contract: never edited by hand.

/**
 * The fixtures of `fixtures/api/` the contract cites as examples, by operation and status: what
 * the fake client of the tests may answer to each (`src/test/fixtures.ts`).
 */
export interface Examples {
  "DELETE /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}": {
    200: "node_deleted" | "node_deleted_amendment" | "node_deleted_provision_moved" | "node_summary_deleted" | "node_summary_emptied";
  };
  "GET /access-roles": {
    200: "access_roles" | "access_roles_by_updated_by" | "access_roles_composed" | "access_roles_unheld" | "access_roles_updated_by_anonymized" | "access_roles_updated_by_deactivated";
  };
  "GET /access-roles/{access_role_id}": {
    200: "access_role";
  };
  "GET /audit-events": {
    200: "audit_events" | "audit_events_administration" | "audit_events_anonymized_actor" | "audit_events_anonymized_object" | "audit_events_auditor" | "audit_events_by_actor" | "audit_events_by_client" | "audit_events_by_object_label" | "audit_events_correlation" | "audit_events_empty" | "audit_events_exited" | "audit_events_import_applied" | "audit_events_manager_added" | "audit_events_manager_changed" | "audit_events_manager_removed" | "audit_events_page" | "audit_events_project" | "audit_events_restored" | "audit_events_revision_abandoned" | "audit_events_search" | "audit_events_sorted_by_client";
  };
  "GET /audit-events/facets": {
    200: "audit_facets" | "audit_facets_anonymized" | "audit_facets_clients";
  };
  "GET /backup-schedule": {
    200: "backup_schedule" | "backup_schedule_disabled" | "backup_schedule_weekly";
  };
  "GET /backups": {
    200: "backups" | "backups_beyond" | "backups_by_size" | "backups_during_backup" | "backups_empty" | "backups_manual" | "backups_period" | "backups_reader" | "backups_retained" | "backups_unverified";
  };
  "GET /backups/{backup_id}": {
    200: "backup" | "backup_pending";
  };
  "GET /external-backup-locations": {
    200: "external_backup_locations" | "external_backup_locations_none";
  };
  "GET /health": {
    200: "liveness" | "liveness_maintenance" | "liveness_maintenance_abandoned";
  };
  "GET /health/ready": {
    200: "readiness";
  };
  "GET /identity-sync-schedule": {
    200: "identity_sync_schedule";
  };
  "GET /identity-syncs/latest": {
    200: "identity_sync_report" | "identity_sync_report_anonymized" | "identity_sync_report_flagged";
  };
  "GET /installation": {
    200: "installation" | "installation_english";
  };
  "GET /me": {
    200: "me" | "me_auditor" | "me_chart_series_patterns" | "me_dark" | "me_directory" | "me_english" | "me_estimator" | "me_grid_settings" | "me_manager" | "me_task_tree_colors" | "me_technical" | "me_timeline_colors" | "me_with_avatar" | "me_without_administration" | "me_without_preferences" | "me_without_roles";
  };
  "GET /me/client-grants": {
    200: "client_grants" | "client_grants_empty";
  };
  "GET /permissions": {
    200: "permissions";
  };
  "GET /portfolio/cost-curve": {
    200: "portfolio_cost_curve" | "portfolio_cost_curve_credit" | "portfolio_cost_curve_payment_delays";
  };
  "GET /portfolio/cost-structure": {
    200: "volume/portfolio_cost_structure" | "volume/portfolio_cost_structure_hourly_rate_missing";
  };
  "GET /portfolio/performance": {
    200: "volume/portfolio_performance";
  };
  "GET /portfolio/pilot-health": {
    200: "pilot_health" | "pilot_health_completed";
  };
  "GET /portfolio/projects": {
    200: "portfolio_projects_empty" | "volume/portfolio_projects" | "volume/portfolio_projects_filtered" | "volume/portfolio_projects_page";
  };
  "GET /portfolio/risks": {
    200: "volume/portfolio_risks";
  };
  "GET /portfolio/value": {
    200: "volume/portfolio_value";
  };
  "GET /portfolio/workload": {
    200: "portfolio_workload" | "portfolio_workload_completed" | "portfolio_workload_org_node";
  };
  "GET /projects": {
    200: "projects" | "projects_default_states" | "projects_empty" | "projects_period" | "projects_planning_only" | "projects_search_code" | "projects_with_created";
  };
  "GET /projects/{project_id}": {
    200: "activities/project_created_with_activity" | "project" | "project_actual_cost_mapping_incomplete" | "project_background_task_running" | "project_completed" | "project_created" | "project_participant" | "project_planning_only" | "project_pricing" | "project_pricing_estimator" | "project_reader" | "project_rescue" | "project_revision_opened" | "project_without_current_revision";
  };
  "GET /projects/{project_id}/actual-costs": {
    200: "actual_costs" | "actual_costs_after_exclusion" | "actual_costs_empty" | "actual_costs_page" | "actual_costs_subproject";
  };
  "GET /projects/{project_id}/contributor-candidates": {
    200: "contributor_candidates" | "contributor_candidates_empty" | "contributor_candidates_more";
  };
  "GET /projects/{project_id}/contributors": {
    200: "contributors" | "contributors_anonymized" | "contributors_by_name" | "contributors_inactive" | "contributors_search" | "contributors_without_active_manager";
  };
  "GET /projects/{project_id}/contributors/suggestions": {
    200: "contributor_suggestions" | "contributor_suggestions_empty";
  };
  "GET /projects/{project_id}/cost-imports": {
    200: "cost_imports" | "cost_imports_beyond" | "cost_imports_empty";
  };
  "GET /projects/{project_id}/estimate-indicators": {
    200: "estimate_indicators" | "estimate_indicators_breakdown" | "estimate_indicators_missing_rates" | "estimate_indicators_work_package_without_task" | "volume/estimate_indicators_volume";
  };
  "GET /projects/{project_id}/estimate-indicators/missing-rates": {
    200: "missing_rates" | "missing_rates_none";
  };
  "GET /projects/{project_id}/imports": {
    200: "imports" | "imports_empty" | "imports_filtered" | "imports_page";
  };
  "GET /projects/{project_id}/imports/{import_id}": {
    200: "import_actual_costs_analysed" | "import_actual_costs_column_ignored" | "import_actual_costs_dotted_code" | "import_actual_costs_duplicate_line" | "import_actual_costs_first" | "import_actual_costs_task_purged" | "import_actual_costs_unknown_elements" | "import_analysed" | "import_analysing" | "import_apply_refused_permission" | "import_estimate_task_without_hours" | "import_filtered_analysed" | "import_planning_calendar_gap" | "import_planning_calendar_gap_refused" | "import_planning_mismatch" | "import_planning_non_working_day" | "import_planning_other_constants" | "import_planning_provision_moved" | "import_planning_rejected" | "import_remaining_ambiguous_label" | "import_remaining_amount_rounded" | "import_remaining_analysed" | "import_remaining_completed_task" | "import_remaining_completed_tasks" | "import_remaining_duplicate_lineage" | "import_remaining_subproject_held" | "import_remaining_unknown_subproject";
  };
  "GET /projects/{project_id}/indicators": {
    200: "project_indicators" | "project_indicators_marked" | "project_indicators_subproject" | "project_indicators_without_current_revision";
  };
  "GET /projects/{project_id}/indicators/cost-curve": {
    200: "cost_curve" | "cost_curve_amendment" | "cost_curve_payment_delays" | "cost_curve_subproject" | "cost_curve_subproject_empty" | "cost_curve_subproject_empty_payment_delays" | "cost_curve_subproject_unbudgeted";
  };
  "GET /projects/{project_id}/indicators/earned-value-curves": {
    200: "earned_value_curves" | "earned_value_curves_occurrence";
  };
  "GET /projects/{project_id}/indicators/index-history": {
    200: "index_history" | "index_history_subproject" | "index_history_without_current_revision";
  };
  "GET /projects/{project_id}/indicators/milestone-tracking": {
    200: "milestone_tracking" | "milestone_tracking_none" | "milestone_tracking_overdue";
  };
  "GET /projects/{project_id}/next-state": {
    200: "next_state" | "next_state_completed" | "next_state_created" | "next_state_pricing" | "next_state_pricing_without_code";
  };
  "GET /projects/{project_id}/remaining-indicators": {
    200: "remaining_indicators" | "remaining_indicators_over_budget";
  };
  "GET /projects/{project_id}/remaining-indicators/startable-tasks": {
    200: "startable_tasks" | "startable_tasks_awaiting_own_lines" | "startable_tasks_milestone";
  };
  "GET /projects/{project_id}/revisions": {
    200: "activities/revisions_activity_changed" | "activities/revisions_marked_without_activity" | "revisions" | "revisions_amendment_abandoned" | "revisions_amendment_merged" | "revisions_designation_open" | "revisions_empty" | "revisions_marked" | "revisions_project_created";
  };
  "GET /projects/{project_id}/revisions/comparison": {
    200: "comparison" | "comparison_current" | "comparison_differences" | "comparison_identical" | "comparison_moved" | "comparison_planning" | "volume/comparison_volume";
  };
  "GET /projects/{project_id}/revisions/{revision_id}": {
    200: "revision" | "revision_completed_project" | "revision_created" | "revision_estimator" | "revision_importing" | "revision_marked" | "revision_marked_merge_offered" | "revision_marking" | "revision_offer" | "revision_rate_update_offered" | "revision_reader" | "revision_without_project_settings" | "revision_without_tasks";
  };
  "GET /projects/{project_id}/revisions/{revision_id}/rate-update": {
    200: "activities/rate_update_activity_changed" | "activities/rate_update_activity_taken" | "activities/rate_update_activity_withdrawn" | "rate_update" | "rate_update_none";
  };
  "GET /projects/{project_id}/revisions/{revision_id}/structures": {
    200: "structures" | "structures_amendments" | "structures_estimator" | "structures_next_revision" | "structures_own_estimate_late" | "structures_without_tasks";
  };
  "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/merge": {
    200: "structure_merge_report" | "structure_merge_report_horizon_exceeded" | "structure_merge_report_link_cycle" | "structure_merge_report_link_forbidden" | "structure_merge_report_provision_moved" | "structure_merge_report_refused" | "structure_merge_report_started_task";
  };
  "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes": {
    200: "nodes" | "nodes_amendment" | "nodes_amendment_differences" | "nodes_awaiting_own_lines" | "nodes_core" | "nodes_empty" | "nodes_estimate" | "nodes_estimate_filtered" | "nodes_estimate_hours" | "nodes_estimate_sorted" | "nodes_from_risk" | "nodes_installation" | "nodes_milestone" | "nodes_nested" | "nodes_planning" | "nodes_risk_estimate" | "nodes_risk_estimate_occurred" | "nodes_risk_estimate_pruned" | "nodes_risk_occurred" | "nodes_summaries" | "nodes_summaries_leaves" | "nodes_timeline" | "volume/nodes_thousand";
  };
  "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/dependencies": {
    200: "dependencies_labour" | "dependencies_labour_category" | "dependencies_manual_float" | "dependencies_provision" | "dependencies_provision_subproject" | "dependencies_summary" | "dependencies_summary_moved" | "dependencies_task_amount" | "volume/summary_dependencies";
  };
  "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/rebase": {
    200: "structure_rebase_report" | "structure_rebase_report_link_removed" | "structure_rebase_report_refused" | "structure_rebase_report_risk" | "structure_rebase_report_risk_clean" | "structure_rebase_report_risk_refused";
  };
  "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/rows/{row_number}": {
    200: "row_number_estimate_line" | "row_number_task";
  };
  "GET /projects/{project_id}/risks": {
    200: "risks" | "risks_empty" | "risks_filtered" | "risks_opportunity" | "risks_own_estimate_late" | "risks_page" | "risks_trend_down" | "risks_trend_stable";
  };
  "GET /projects/{project_id}/risks/coverage": {
    200: "risk_coverage" | "risk_coverage_opportunity" | "risk_coverage_reestimated";
  };
  "GET /projects/{project_id}/risks/matrix": {
    200: "risk_matrix" | "risk_matrix_no_basis" | "risk_matrix_opportunity";
  };
  "GET /projects/{project_id}/risks/{risk_id}": {
    200: "risk" | "risk_dismissed_category_deactivated" | "risk_occurred_detail" | "risk_uncited" | "risk_without_current_revision";
  };
  "GET /projects/{project_id}/risks/{risk_id}/occurrence": {
    200: "risk_occurrence_report" | "risk_occurrence_report_abandoned_task" | "risk_occurrence_report_completed_task";
  };
  "GET /projects/{project_id}/risks/{risk_id}/reviews": {
    200: "risk_reviews" | "risk_reviews_reviewed";
  };
  "GET /projects/{project_id}/spending": {
    200: "spending" | "spending_marked_remaining" | "spending_payment_delays" | "spending_reference_budget" | "spending_subproject";
  };
  "GET /projects/{project_id}/state-transitions": {
    200: "state_transitions" | "state_transitions_exited";
  };
  "GET /projects/{project_id}/subprojects": {
    200: "subprojects" | "subprojects_by_label" | "subprojects_completed" | "subprojects_estimated" | "subprojects_with_actual_costs";
  };
  "GET /projects/{project_id}/timelines": {
    200: "timelines" | "timelines_empty";
  };
  "GET /projects/{project_id}/work-breakdown": {
    200: "work_breakdown" | "work_breakdown_default" | "work_breakdown_order_items" | "work_breakdown_search";
  };
  "GET /projects/{project_id}/workload": {
    200: "workload" | "workload_marked_remaining" | "workload_org_node" | "workload_reference_budget";
  };
  "GET /reference/activities": {
    200: "activities" | "activities/activities_chooser" | "activities/activities_declared" | "activities/activities_with_inactive";
  };
  "GET /reference/actual-cost-mapping": {
    200: "actual_cost_mapping" | "actual_cost_mapping_empty";
  };
  "GET /reference/calendars": {
    200: "calendars" | "calendars_reader" | "calendars_with_inactive";
  };
  "GET /reference/cost-categories": {
    200: "volume/cost_categories" | "volume/cost_categories_page" | "volume/cost_categories_reader" | "volume/cost_categories_type_deactivated";
  };
  "GET /reference/cost-categories/{cost_category_id}/hourly-rates": {
    200: "activities/hourly_rates_activity" | "volume/hourly_rates";
  };
  "GET /reference/cost-types": {
    200: "cost_types" | "cost_types_reader" | "cost_types_with_inactive";
  };
  "GET /reference/duration-units": {
    200: "duration_units";
  };
  "GET /reference/hourly-rates": {
    200: "activities/hourly_rate_grid_default_taken" | "activities/hourly_rate_grid_own_rates" | "volume/hourly_rate_grid" | "volume/hourly_rate_grid_bounded" | "volume/hourly_rate_grid_by_rate";
  };
  "GET /reference/org-nodes": {
    200: "org_nodes" | "org_nodes_ranked" | "org_nodes_reader" | "org_nodes_with_inactive";
  };
  "GET /reference/readiness": {
    200: "reference_readiness" | "reference_readiness_incomplete" | "reference_readiness_without_provision";
  };
  "GET /reference/resource-roles": {
    200: "resource_roles" | "resource_roles_bounded" | "resource_roles_reader" | "resource_roles_reference";
  };
  "GET /reference/settings": {
    200: "reference_settings" | "reference_settings_without_role";
  };
  "GET /system/status": {
    200: "system_status" | "system_status_backup_failed" | "system_status_copy_failed" | "system_status_error_rate_abnormal" | "system_status_identity_sync_failed" | "system_status_restore_test_failed" | "system_status_storage_full" | "system_status_task_queue_stalled";
  };
  "GET /tasks": {
    200: "tasks_none" | "tasks_running";
  };
  "GET /tasks/{task_id}": {
    200: "identity_sync_succeeded" | "task_exit_mark_failed" | "task_exit_mark_relaunched" | "task_exit_mark_relaunched_succeeded" | "task_exit_mark_running" | "task_exit_mark_succeeded" | "task_export_succeeded" | "task_export_tree_image_too_large" | "task_failed" | "task_import_analysis_failed" | "task_import_apply_failed" | "task_import_provision_without_task" | "task_import_succeeded" | "task_interrupted_by_restore" | "task_mark_own_estimates_failed" | "task_mark_relaunched" | "task_merge_horizon_exceeded" | "task_merge_link_cycle" | "task_merge_link_forbidden" | "task_merge_outside_work_package" | "task_merge_own_estimates_failed" | "task_merge_running" | "task_merge_succeeded" | "task_open_horizon_exceeded" | "task_open_running" | "task_open_succeeded" | "task_restore_backup_newer_version" | "task_restore_verification_failed" | "task_running" | "task_succeeded";
  };
  "GET /technical-accounts/declared": {
    200: "technical_accounts_declared" | "technical_accounts_declared_empty";
  };
  "GET /users": {
    200: "users" | "users_anonymized" | "users_by_access_role" | "users_by_created_at" | "users_created_by_platform" | "users_inactive" | "users_page" | "users_search" | "users_technical" | "users_without_access_role";
  };
  "GET /users/{user_id}": {
    200: "user" | "user_anonymized" | "user_deactivated" | "user_outranking" | "user_technical";
  };
  "PATCH /access-roles/{access_role_id}": {
    200: "access_role_marking_granted" | "access_role_renamed" | "access_role_updated";
  };
  "PATCH /backups/{backup_id}": {
    200: "backup_released" | "backup_retained";
  };
  "PATCH /me/preferences": {
    200: "preferences" | "preferences_chart_series_patterns" | "preferences_dark" | "preferences_details_panel" | "preferences_page_size" | "preferences_project_states" | "preferences_risk_matrix_unfolded" | "preferences_task_tree_colors" | "preferences_timeline_lanes";
  };
  "PATCH /projects/{project_id}": {
    200: "activities/project_activity_changed" | "project_updated";
  };
  "PATCH /projects/{project_id}/revisions/{revision_id}": {
    200: "revision_updated";
  };
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}": {
    200: "structure_label_updated" | "volume/structure_planning_start_advanced";
  };
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/estimate-line": {
    200: "estimate_line_entered" | "estimate_line_hours_amendment" | "estimate_line_payment_delay_amendment" | "estimate_line_rebudgeted_amendment" | "estimate_line_redated" | "estimate_line_subproject_changed" | "estimate_line_updated" | "estimate_line_updated_amendment";
  };
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/task": {
    200: "task_attached" | "task_dates_conflicting" | "task_dates_entered" | "task_description_entered" | "task_duration_entered" | "task_duration_entered_amendment" | "task_milestone_dated" | "task_mode_changed" | "task_renamed" | "volume/task_lengthened";
  };
  "PATCH /projects/{project_id}/risks/{risk_id}": {
    200: "risk_updated";
  };
  "PATCH /projects/{project_id}/subprojects/{subproject_id}": {
    200: "subproject_updated";
  };
  "PATCH /reference/activities/{activity_id}": {
    200: "activities/activity_updated";
  };
  "PATCH /reference/calendars/{calendar_id}": {
    200: "calendar_updated";
  };
  "PATCH /reference/cost-categories/{cost_category_id}": {
    200: "cost_category_updated";
  };
  "PATCH /reference/cost-types/{cost_type_id}": {
    200: "cost_type_updated";
  };
  "PATCH /reference/org-nodes/{org_node_id}": {
    200: "org_node_renamed_under_inactive" | "org_node_updated";
  };
  "PATCH /reference/resource-roles/{resource_role_id}": {
    200: "resource_role_updated";
  };
  "PATCH /reference/settings": {
    200: "reference_settings_company_updated" | "reference_settings_matrix_updated" | "reference_settings_thresholds_updated";
  };
  "PATCH /users/{user_id}": {
    200: "user_renamed" | "user_renamed_deactivated" | "user_technical_relabelled";
  };
  "POST /access-roles": {
    201: "access_role_created";
  };
  "POST /backups": {
    202: "task_backup_queued";
  };
  "POST /chunked-uploads": {
    201: "chunked_upload";
  };
  "POST /chunked-uploads/{chunked_upload_id}/completion": {
    201: "chunked_upload_completed" | "file_upload_external_backup";
  };
  "POST /external-backup-locations/{location_name}/test": {
    200: "external_backup_location_test_failed" | "external_backup_location_tested";
  };
  "POST /file-uploads": {
    201: "file_upload";
  };
  "POST /identity-syncs": {
    202: "identity_sync_queued";
  };
  "POST /portfolio/exports": {
    202: "task_portfolio_export_queued";
  };
  "POST /projects": {
    201: "activities/project_created_with_activity" | "project_created";
  };
  "POST /projects/{project_id}/exit": {
    200: "project_completed";
    202: "task_exit_mark_queued" | "task_exit_mark_relaunched";
  };
  "POST /projects/{project_id}/exports": {
    202: "task_export_queued";
  };
  "POST /projects/{project_id}/imports": {
    202: "import_analysing";
  };
  "POST /projects/{project_id}/imports/{import_id}/apply": {
    202: "task_import_queued";
  };
  "POST /projects/{project_id}/revisions": {
    202: "task_open_queued";
  };
  "POST /projects/{project_id}/revisions/{revision_id}/mark": {
    202: "task_mark_queued" | "task_mark_relaunched";
  };
  "POST /projects/{project_id}/revisions/{revision_id}/rate-update": {
    200: "rate_update_applied";
  };
  "POST /projects/{project_id}/revisions/{revision_id}/redo": {
    200: "redo_task_renamed" | "redo_task_renamed_two_left";
  };
  "POST /projects/{project_id}/revisions/{revision_id}/skeleton": {
    201: "skeleton_generated";
  };
  "POST /projects/{project_id}/revisions/{revision_id}/structures": {
    201: "amendment_created";
  };
  "POST /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/merge": {
    202: "task_merge_queued";
  };
  "POST /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes": {
    201: "estimate_line_created" | "estimate_line_created_after_subtask" | "estimate_line_created_labelled" | "node_created" | "node_created_child" | "node_created_manual";
  };
  "POST /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/move": {
    200: "nodes_indented" | "nodes_moved" | "nodes_reordered";
  };
  "POST /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/paste": {
    200: "paste_applied" | "paste_applied_amendment" | "paste_applied_amendment_skipping" | "paste_applied_creating" | "paste_applied_inserting" | "paste_applied_partial" | "paste_applied_rejudged";
  };
  "POST /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/paste-preview": {
    200: "paste_plan" | "paste_plan_amendment" | "paste_plan_amendment_skipping" | "paste_plan_amendment_target_removed" | "paste_plan_creating" | "paste_plan_creating_lines" | "paste_plan_inserting_dates_ignored" | "paste_plan_inserting_headers" | "paste_plan_inserting_reordered" | "paste_plan_kind_not_shown" | "paste_plan_partial_reading" | "paste_plan_refused_motive" | "paste_plan_subproject_held" | "paste_plan_unknown_category" | "paste_plan_without_hours";
  };
  "POST /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/rebase": {
    200: "structure_rebased" | "structure_rebased_risk";
  };
  "POST /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/recompose": {
    200: "structure_recomposed" | "structure_recomposed_late";
  };
  "POST /projects/{project_id}/revisions/{revision_id}/undo": {
    200: "undo_task_renamed" | "undo_task_renamed_one_left";
  };
  "POST /projects/{project_id}/risks": {
    201: "risk_created";
  };
  "POST /projects/{project_id}/risks/{risk_id}/occurrence": {
    202: "task_occurrence_queued";
  };
  "POST /projects/{project_id}/risks/{risk_id}/reviews": {
    201: "risk_dismissed" | "risk_reidentified" | "risk_reviewed";
  };
  "POST /projects/{project_id}/subprojects": {
    201: "subproject_created";
  };
  "POST /projects/{project_id}/timelines": {
    201: "timeline_created";
  };
  "POST /reference/activities": {
    201: "activities/activity_created";
  };
  "POST /reference/calendars": {
    201: "calendar_created";
  };
  "POST /reference/cost-categories": {
    201: "cost_category_created";
  };
  "POST /reference/cost-types": {
    201: "cost_type_created";
  };
  "POST /reference/org-nodes": {
    201: "org_node_created";
  };
  "POST /reference/resource-roles": {
    201: "resource_role_created";
  };
  "POST /restores": {
    202: "task_restore_queued";
  };
  "POST /technical-accounts": {
    201: "technical_account_attached";
  };
  "POST /users": {
    201: "user_created" | "user_created_invited";
  };
  "POST /users/{user_id}/anonymization": {
    200: "user_anonymized";
  };
  "POST /users/{user_id}/password-link": {
    201: "password_setup_link";
  };
  "PUT /backup-schedule": {
    200: "backup_schedule_set";
  };
  "PUT /chunked-uploads/{chunked_upload_id}/parts/{part_number}": {
    200: "chunked_upload_part";
  };
  "PUT /identity-sync-schedule": {
    200: "identity_sync_schedule_set";
  };
  "PUT /projects/{project_id}/actual-costs/{cost_line_id}/tracked-scope": {
    200: "actual_cost_excluded" | "actual_cost_reinstated";
  };
  "PUT /projects/{project_id}/contributors": {
    200: "contributors_set" | "contributors_set_by_rescuer";
  };
  "PUT /projects/{project_id}/imports/{import_id}/duration-rule": {
    200: "import_planning_other_constants";
    202: "import_duration_rule_set";
  };
  "PUT /projects/{project_id}/reference-revision": {
    200: "reference_designated";
  };
  "PUT /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/predecessors": {
    200: "predecessor_set" | "predecessors_entered";
  };
  "PUT /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/progress": {
    200: "milestone_completed" | "milestone_reopened" | "task_reopened" | "task_started";
  };
  "PUT /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/remaining": {
    200: "remaining_reestimated";
  };
  "PUT /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/tracking": {
    200: "node_tracked";
  };
  "PUT /projects/{project_id}/risks/{risk_id}/provision": {
    200: "risk_provision_moved";
  };
  "PUT /projects/{project_id}/work-breakdown": {
    200: "work_breakdown_saved";
  };
  "PUT /reference/activities/{activity_id}/activation": {
    200: "activities/activity_deactivated";
  };
  "PUT /reference/actual-cost-mapping": {
    200: "actual_cost_mapping_updated";
  };
  "PUT /reference/calendars/{calendar_id}/activation": {
    200: "calendar_deactivated";
  };
  "PUT /reference/calendars/{calendar_id}/default": {
    200: "calendar_default";
  };
  "PUT /reference/cost-categories/{cost_category_id}/activation": {
    200: "cost_category_deactivated";
  };
  "PUT /reference/cost-categories/{cost_category_id}/hourly-rates/{year}": {
    200: "activities/hourly_rate_own_entered" | "hourly_rate_added_year" | "hourly_rate_corrected" | "hourly_rate_entered";
  };
  "PUT /reference/cost-types/{cost_type_id}/activation": {
    200: "cost_type_deactivated";
  };
  "PUT /reference/duration-units": {
    200: "duration_units_updated";
  };
  "PUT /reference/org-nodes/{org_node_id}/activation": {
    200: "org_node_deactivated" | "org_node_deactivated_with_descendants" | "org_node_reactivated";
  };
  "PUT /reference/resource-roles/{resource_role_id}/activation": {
    200: "resource_role_deactivated" | "resource_role_reactivated";
  };
  "PUT /users/{user_id}/access-roles": {
    200: "user_access_roles_cleared" | "user_access_roles_set" | "user_access_roles_two";
  };
  "PUT /users/{user_id}/activation": {
    200: "user_deactivated" | "user_reactivated";
  };
}
