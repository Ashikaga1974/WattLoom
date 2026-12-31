"""Fehlerklassen der Einzelimporte."""


class DuplicateActivityError(ValueError):
    """Die Aktivität ist schon in der DB. Eigene Klasse, damit der Ordner-Watcher Dubletten von
    kaputten Dateien unterscheiden kann. ValueError bleibt Basis für bestehende Aufrufer."""

    def __init__(self, activity_id: int, start_date: str, is_ride: bool) -> None:
        start_label = start_date[:16].replace("T", " ")
        super().__init__(f"Aktivität vom {start_label} UTC bereits importiert (ID {activity_id})")
        self.activity_id = activity_id
        self.is_ride = is_ride
