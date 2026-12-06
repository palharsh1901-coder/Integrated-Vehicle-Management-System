def make_decision(data):

    insurance = data.get("insurance")
    incident = data.get("incident")

    # 1. Check theft
    if incident and incident.get("theft_status") == "Stolen":
        return "SUSPICIOUS - STOLEN VEHICLE"

    # 2. Check shredding
    if incident and incident.get("shredding_status") == "Shredded":
        return "SUSPICIOUS - SHREDDED VEHICLE"

    # 3. Check registration
    if not data.get("registration"):
        return "NOT REGISTERED"

    # 4. Check insurance
    if not insurance:
        return "UNINSURED"

    if insurance.get("insurance_status") == "Expired":
        return "UNINSURED"

    if insurance.get("insurance_status") == "Active":
        return "INSURED"

    return "UNKNOWN"