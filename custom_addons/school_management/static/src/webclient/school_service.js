/** @odoo-module **/

import { browser } from "@web/core/browser/browser";
import { registry } from "@web/core/registry";
import { session } from "@web/session";
import { cookie } from "@web/core/browser/cookie";

const SIDS_HASH_SEPARATOR = "-";

function parseSchoolIds(sids, separator = ",") {
    if (typeof sids === "string") {
        return sids
            .split(separator)
            .map(Number)
            .filter((id) => Number.isInteger(id) && id > 0);
    }
    if (typeof sids === "number") {
        return [sids];
    }
    return [];
}

function formatSchoolIds(sids, separator = ",") {
    return sids.join(separator);
}

function getSchoolIdsFromBrowser(hash) {
    if ("sids" in hash) {
        let separator = SIDS_HASH_SEPARATOR;
        if (typeof hash.sids === "string" && !hash.sids.includes(SIDS_HASH_SEPARATOR)) {
            separator = ",";
        }
        return parseSchoolIds(hash.sids, separator);
    }
    if (cookie.get("sids")) {
        return parseSchoolIds(cookie.get("sids"));
    }
    // Backward compatibility: single school_id cookie/hash
    if ("school_id" in hash) {
        return parseSchoolIds(String(hash.school_id), SIDS_HASH_SEPARATOR);
    }
    if (cookie.get("school_id")) {
        return parseSchoolIds(cookie.get("school_id"));
    }
    return [];
}

function computeActiveSchoolIds(sids, allowedSchools, preferredSchoolId) {
    let activeSchoolIds = (sids || []).filter((id) => id in allowedSchools);
    if (!activeSchoolIds.length) {
        if (preferredSchoolId && preferredSchoolId in allowedSchools) {
            activeSchoolIds = [preferredSchoolId];
        } else {
            const ids = Object.keys(allowedSchools).map(Number);
            activeSchoolIds = ids.length ? [ids[0]] : [];
        }
    }
    return activeSchoolIds;
}

export const schoolService = {
    dependencies: ["user", "router", "orm"],
    start(env, { user, router, orm }) {
        const userSchools = session.user_schools || {
            current_school: false,
            allowed_schools: {},
        };
        const allowedSchools = userSchools.allowed_schools || {};
        const activeSchoolIds = computeActiveSchoolIds(
            getSchoolIdsFromBrowser(router.current.hash),
            allowedSchools,
            userSchools.current_school
        );

        if (activeSchoolIds.length) {
            const sidsHash = formatSchoolIds(activeSchoolIds, SIDS_HASH_SEPARATOR);
            router.replaceState({ sids: sidsHash, school_id: activeSchoolIds[0] }, { lock: true });
            cookie.set("sids", formatSchoolIds(activeSchoolIds));
            cookie.set("school_id", String(activeSchoolIds[0]));
            user.updateContext({
                allowed_school_ids: activeSchoolIds.slice(),
                school_id: activeSchoolIds[0],
            });
        } else {
            user.updateContext({
                allowed_school_ids: [],
                school_id: false,
            });
        }

        return {
            allowedSchools,

            get activeSchoolIds() {
                return activeSchoolIds.slice();
            },

            get currentSchool() {
                return activeSchoolIds.length ? allowedSchools[activeSchoolIds[0]] : false;
            },

            get currentSchoolId() {
                return activeSchoolIds.length ? activeSchoolIds[0] : false;
            },

            getSchool(schoolId) {
                return allowedSchools[schoolId];
            },

            /**
             * @param {number[]} schoolIds selected schools; first id is the current school
             */
            setSchools(schoolIds) {
                const newSchoolIds = (schoolIds || []).filter((id) => id in allowedSchools);
                const ids = newSchoolIds.length
                    ? newSchoolIds
                    : activeSchoolIds.length
                      ? [activeSchoolIds[0]]
                      : [];

                const sidsHash = formatSchoolIds(ids, SIDS_HASH_SEPARATOR);
                router.pushState({ sids: sidsHash, school_id: ids[0] || false }, { lock: true });
                cookie.set("sids", formatSchoolIds(ids));
                if (ids[0]) {
                    cookie.set("school_id", String(ids[0]));
                } else {
                    cookie.set("school_id", "");
                }

                if (user.userId && ids[0]) {
                    orm.write("res.users", [user.userId], { school_id: ids[0] }).catch(() => {
                        // Preference write is best-effort; cookie/context still apply.
                    });
                }

                browser.setTimeout(() => browser.location.reload());
            },

            /** @deprecated use setSchools */
            async setSchool(schoolId) {
                this.setSchools([schoolId]);
            },
        };
    },
};

registry.category("services").add("school", schoolService);
