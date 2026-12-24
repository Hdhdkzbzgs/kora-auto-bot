    session = build_session()

    try:
        existing = get_json(session, f"{BASE_URL}/api/manual-matches")
        if not isinstance(existing, list):
            raise RuntimeError("/api/manual-matches did not return a JSON array")
    except (requests.RequestException, RuntimeError) as exc:
        log.exception("Cannot read existing matches; stopping to avoid duplicate/unsafe writes: %s", exc)
        return 1

    cards = fetch_cards(session)
    log.info("Discovered %d cards across yesterday/today/tomorrow", len(cards))
    seen = set()
    added_or_updated = 0

    for card, match_date in cards:
        try:
            data = make_match_data(card, match_date, session)
            if not data:
                continue
            key = (data["home_name"].casefold(), data["away_name"].casefold(), match_date)
            if key in seen:
                continue
            seen.add(key)
            sync_match(session, data, existing)
            added_or_updated += 1
        except (requests.RequestException, ValueError, KeyError) as exc:
            log.exception("Error processing one match: %s", exc)

    log.info("Sync finished. Processed %d unique fixtures.", added_or_updated)
    return 0


if __name__ == "__main__":
    sys.exit(main())
