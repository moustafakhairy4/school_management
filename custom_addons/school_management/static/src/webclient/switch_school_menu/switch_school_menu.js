/** @odoo-module **/

import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { debounce } from "@web/core/utils/timing";

import { Component, useChildSubEnv, useState } from "@odoo/owl";

export class SchoolSelector {
    constructor(schoolService, toggleDelay) {
        this.schoolService = schoolService;
        this.selectedSchoolIds = schoolService.activeSchoolIds.slice();
        this._debouncedApply = debounce(() => this._apply(), toggleDelay);
    }

    isSchoolSelected(schoolId) {
        return this.selectedSchoolIds.includes(schoolId);
    }

    switchSchool(mode, schoolId) {
        if (mode === "toggle") {
            const before = this.selectedSchoolIds.join(",");
            if (this.selectedSchoolIds.includes(schoolId)) {
                this._deselectSchool(schoolId);
            } else {
                this._selectSchool(schoolId);
            }
            if (this.selectedSchoolIds.join(",") !== before) {
                this._debouncedApply();
            }
        } else if (mode === "loginto") {
            if (this.selectedSchoolIds.length === 1) {
                this.selectedSchoolIds.splice(0, this.selectedSchoolIds.length);
            }
            this._selectSchool(schoolId, true);
            this._apply();
        }
    }

    _selectSchool(schoolId, unshift = false) {
        if (!this.selectedSchoolIds.includes(schoolId)) {
            if (unshift) {
                this.selectedSchoolIds.unshift(schoolId);
            } else {
                this.selectedSchoolIds.push(schoolId);
            }
        } else if (unshift) {
            const index = this.selectedSchoolIds.findIndex((id) => id === schoolId);
            this.selectedSchoolIds.splice(index, 1);
            this.selectedSchoolIds.unshift(schoolId);
        }
    }

    _deselectSchool(schoolId) {
        // Keep at least one school selected (same as companies).
        if (this.selectedSchoolIds.length <= 1) {
            return;
        }
        const index = this.selectedSchoolIds.indexOf(schoolId);
        if (index !== -1) {
            this.selectedSchoolIds.splice(index, 1);
        }
    }

    _apply() {
        this.schoolService.setSchools(this.selectedSchoolIds.slice());
    }
}

export class SwitchSchoolItem extends Component {
    static template = "school_management.SwitchSchoolItem";
    static components = { DropdownItem };
    static props = {
        school: {},
    };

    setup() {
        this.schoolService = useService("school");
        this.schoolSelector = useState(this.env.schoolSelector);
    }

    get isSchoolSelected() {
        return this.schoolSelector.isSchoolSelected(this.props.school.id);
    }

    get isCurrent() {
        return this.props.school.id === this.schoolService.currentSchoolId;
    }

    logIntoSchool() {
        this.schoolSelector.switchSchool("loginto", this.props.school.id);
    }

    toggleSchool() {
        this.schoolSelector.switchSchool("toggle", this.props.school.id);
    }
}

export class SwitchSchoolMenu extends Component {
    static template = "school_management.SwitchSchoolMenu";
    static components = { Dropdown, DropdownItem, SwitchSchoolItem };
    static props = {};
    static toggleDelay = 1000;
    static SchoolSelector = SchoolSelector;

    setup() {
        this.schoolService = useService("school");
        this.schoolSelector = useState(
            new this.constructor.SchoolSelector(
                this.schoolService,
                this.constructor.toggleDelay
            )
        );
        useChildSubEnv({ schoolSelector: this.schoolSelector });
    }

    get schools() {
        return Object.values(this.schoolService.allowedSchools).sort((a, b) =>
            a.name.localeCompare(b.name)
        );
    }

    get currentSchoolName() {
        return this.schoolService.currentSchool
            ? this.schoolService.currentSchool.name
            : "Select School";
    }
}

export const systrayItem = {
    Component: SwitchSchoolMenu,
    isDisplayed(env) {
        const school = env.services.school;
        return school && Object.keys(school.allowedSchools || {}).length > 1;
    },
};

registry.category("systray").add("SwitchSchoolMenu", systrayItem, { sequence: 2 });
