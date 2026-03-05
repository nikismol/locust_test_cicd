def register_error_listener(events):
    env_holder = {}

    @events.init.add_listener
    def on_init(environment, **kwargs):
        environment.error_details = []
        env_holder["env"] = environment

    @events.request.add_listener
    def capture_errors(request_type, name, response_time,
                       response_length, response, context,
                       exception, **kwargs):

        environment = env_holder.get("env")
        if not environment:
            return

        status = None
        body = None

        if response is not None:
            status = response.status_code
            try:
                body = response.text[:500]
            except Exception:
                body = "Невозможно прочитать тело ответ"

        if exception or (status is not None and status >= 400):
            environment.error_details.append(
                {
                    "endpoint_alias": name,
                    "method": request_type,
                    "status": status,
                    "response_time": response_time,
                    "payload": context.get("payload") if context else None,
                    "response_body": body
                }
            )
