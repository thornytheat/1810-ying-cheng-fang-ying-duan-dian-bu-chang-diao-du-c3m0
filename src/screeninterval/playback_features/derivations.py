from .contracts import screening_Signals

screening_FEATURE_NAMES = ('buffer_loss', 'projection_age', 'reboots', 'audio_delay', 'restart_pressure', 'buffer_horizon', 'projector_fatigue', 'sync_instability')


def screening_derive(values):
    screening_buffer_loss, screening_projection_age, screening_reboots, screening_audio_delay = screening_scaled_inputs(values)
    screening_restart_pressure = screening_buffer_loss*screening_reboots
    screening_buffer_horizon = screening_buffer_loss*(1-screening_audio_delay)
    screening_projector_fatigue = screening_projection_age*screening_reboots
    screening_sync_instability = screening_audio_delay*(.5+screening_reboots)
    return (screening_buffer_loss, screening_projection_age, screening_reboots, screening_audio_delay,
            screening_restart_pressure, screening_buffer_horizon, screening_projector_fatigue, screening_sync_instability)


def screening_signal_row(ticket):
    screening_derived = screening_derive(ticket.readings)
    return screening_Signals(ticket.reference, ticket.area, screening_derived, ticket.readings, ticket.outcome, ticket.censored)


def screening_scaled_inputs(values):
    screening_buffer_loss, screening_projection_age, screening_reboots, screening_audio_delay = values
    screening_buffer_loss_fraction = (screening_buffer_loss - 1.) / (32. - 1.)
    screening_projection_age_fraction = (screening_projection_age - 1.) / (14. - 1.)
    screening_reboots_fraction = (screening_reboots - 0.) / (10. - 0.)
    screening_audio_delay_fraction = (screening_audio_delay - 0.) / (19. - 0.)
    return screening_buffer_loss_fraction, screening_projection_age_fraction, screening_reboots_fraction, screening_audio_delay_fraction


def screening_feature_facts(values):
    screening_normalized = screening_scaled_inputs(values)
    screening_calculated = screening_derive(values)
    return [{'field': name, 'raw': raw, 'position': round(screening_pos, 4), 'derived': round(screening_mix, 5)}
            for name, raw, screening_pos, screening_mix in zip(screening_FEATURE_NAMES[:4], values, screening_normalized, screening_calculated[4:], strict=True)]
