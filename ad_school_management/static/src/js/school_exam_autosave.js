/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { WarningDialog } from "@web/core/errors/error_dialogs";
import { patch } from "@web/core/utils/patch";
import { Record } from "@web/model/relational_model/record";
import { X2ManyField } from "@web/views/fields/x2many/x2many_field";

async function hasMissingExamDates(record) {
    if (record?.resModel !== "school.exam.class") {
        return false;
    }
    const list = record.data?.exam_subject_ids;
    if (list?.leaveEditMode) {
        await list.leaveEditMode();
    }
    const papers = list?.records || [];
    const missing = papers.filter((r) => !r.data?.date);
    if (missing.length) {
        const names = [
            ...new Set(
                missing
                    .map((r) => r.data?.subject_id?.display_name || r.data?.subject_id?.[1])
                    .filter(Boolean)
            ),
        ];
        const target = names.length ? names.join(", ") : _t("all papers");
        record.model.env.services.dialog.add(WarningDialog, {
            title: _t("Validation Error"),
            message: _t("Exam Date is required for %s before saving.", target),
        });
        return true;
    }
    return false;
}

patch(X2ManyField.prototype, {
    setup() {
        super.setup(...arguments);
        const origOpenRecord = this._openRecord;
        this._openRecord = async (params) => {
            if (
                this.props.record?.resModel === "school.exam" &&
                this.props.name === "class_schedule_ids" &&
                (!this.props.record.resId || this.props.record.dirty)
            ) {
                const saved = await this.props.record.save();
                if (!saved) {
                    return;
                }
            }
            return origOpenRecord(params);
        };
    },
});

patch(Record.prototype, {
    async checkValidity(options = {}) {
        const valid = await super.checkValidity(...arguments);
        if (!valid) {
            return false;
        }
        if (await hasMissingExamDates(this)) {
            return false;
        }
        return true;
    },

    async save(options = {}) {
        if (await hasMissingExamDates(this)) {
            return false;
        }
        return super.save(...arguments);
    },
});