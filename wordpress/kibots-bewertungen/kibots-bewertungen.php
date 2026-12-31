<?php
/**
 * Plugin Name: KI-Bots Bewertungen
 * Description: User bewerten ohne Anmeldung die Modelle des Hermes Agent Benchmark. Jede Bewertung erscheint erst nach Freigabe auf benchmark.ki-bots.org.
 * Version: 1.1.0
 * Requires at least: 6.4
 * Requires PHP: 7.4
 * License: GPL-2.0-or-later
 */
defined( 'ABSPATH' ) || exit;

const KBB_TYP      = 'kb_bewertung';
const KBB_SEITE    = 'https://benchmark.ki-bots.org';
const KBB_MINDEST  = 3; // Ab so vielen freigegebenen Bewertungen erscheint ein Durchschnitt.
const KBB_OFFEN    = 300; // Mehr ungeprüfte Bewertungen nimmt die Schnittstelle nicht an.
const KBB_JE_STUNDE = 5; // Einreichungen je Internetanschluss und Stunde
const KBB_COMPUTER = array( '8 GB RAM', '16 GB RAM', '18 GB RAM', '24 GB RAM', '32 GB RAM', '36 GB RAM', '48 GB RAM', '64 GB RAM', 'Mehr als 64 GB RAM', 'PC mit Grafikkarte' );

/* Bewertungen liegen als eigener Inhaltstyp in WordPress: "Ausstehend" heißt eingereicht, "Veröffentlicht" heißt freigegeben. */
add_action( 'init', function () {
	register_post_type( KBB_TYP, array(
		'labels'           => array(
			'name'               => 'Bewertungen',
			'singular_name'      => 'Bewertung',
			'edit_item'          => 'Bewertung prüfen',
			'search_items'       => 'Bewertungen suchen',
			'not_found'          => 'Keine Bewertungen gefunden',
			'not_found_in_trash' => 'Keine Bewertungen im Papierkorb',
			'all_items'          => 'Alle Bewertungen',
		),
		'public'           => false,
		'show_ui'          => true,
		'show_in_rest'     => false,
		'menu_icon'        => 'dashicons-star-filled',
		'supports'         => array( 'editor' ),
		'map_meta_cap'     => true,
		'capabilities'     => array( // Nur wer fremde Beiträge bearbeiten darf, sieht und prüft Bewertungen.
			'edit_posts'             => 'edit_others_posts',
			'edit_others_posts'      => 'edit_others_posts',
			'edit_published_posts'   => 'edit_others_posts',
			'edit_private_posts'     => 'edit_others_posts',
			'publish_posts'          => 'edit_others_posts',
			'read_private_posts'     => 'edit_others_posts',
			'delete_posts'           => 'edit_others_posts',
			'delete_others_posts'    => 'edit_others_posts',
			'delete_published_posts' => 'edit_others_posts',
			'delete_private_posts'   => 'edit_others_posts',
			'create_posts'           => 'do_not_allow',
		),
	) );
} );

/** Modelle des Benchmarks als Kennung => Name. Fällt die Abfrage aus, gilt die letzte bekannte Liste. */
function kbb_modelle() {
	$liste = get_transient( 'kbb_modelle' );
	if ( is_array( $liste ) ) {
		return $liste;
	}
	$antwort = wp_remote_get( KBB_SEITE . '/modelle.json', array( 'timeout' => 5 ) );
	$neu     = 200 === wp_remote_retrieve_response_code( $antwort ) ? json_decode( wp_remote_retrieve_body( $antwort ), true ) : null;
	$liste   = array();
	foreach ( is_array( $neu ) ? $neu : array() as $kennung => $name ) {
		if ( is_string( $name ) && preg_match( '/^[a-z0-9-]+$/', $kennung ) ) {
			$liste[ $kennung ] = sanitize_text_field( $name );
		}
	}
	if ( $liste ) {
		update_option( 'kbb_modelle_zuletzt', $liste, false );
		set_transient( 'kbb_modelle', $liste, HOUR_IN_SECONDS );
		return $liste;
	}
	$liste = (array) get_option( 'kbb_modelle_zuletzt', array() );
	set_transient( 'kbb_modelle', $liste, 5 * MINUTE_IN_SECONDS );
	return $liste;
}

/** Prüft und speichert eine Einreichung. Sie bleibt unsichtbar, bis sie im Adminbereich freigegeben wird. */
function kbb_einreichen( WP_REST_Request $anfrage ) {
	$feld     = function ( $name ) use ( $anfrage ) {
		$wert = $anfrage->get_param( $name );
		return is_scalar( $wert ) ? (string) $wert : '';
	};
	$fehler   = function ( $text, $status = 400 ) {
		return new WP_Error( 'kbb_fehler', $text, array( 'status' => $status ) );
	};
	$modell   = $feld( 'modell' );
	$sterne   = (int) $feld( 'sterne' );
	$computer = $feld( 'computer' );
	$name     = trim( sanitize_text_field( $feld( 'name' ) ) );
	$zweck    = trim( sanitize_text_field( $feld( 'zweck' ) ) );
	$text     = trim( sanitize_textarea_field( $feld( 'text' ) ) );
	$modelle  = kbb_modelle();

	// Spamschutz: Das unsichtbare Feld füllen nur Programme aus, und Menschen brauchen länger als drei Sekunden.
	if ( '' !== $feld( 'webseite' ) || (int) $feld( 'dauer' ) < 3 ) {
		return $fehler( 'Die Bewertung konnte nicht angenommen werden. Bitte versuche es noch einmal.' );
	}
	if ( ! $modelle ) {
		return $fehler( 'Bewertungen sind gerade nicht möglich. Bitte versuche es später noch einmal.', 503 );
	}
	if ( ! isset( $modelle[ $modell ] ) || $sterne < 1 || $sterne > 5 || ! in_array( $computer, KBB_COMPUTER, true ) ) {
		return $fehler( 'Bitte wähle Sterne und Computer.' );
	}
	if ( '' === $name || '' === $text ) {
		return $fehler( 'Bitte gib einen Nickname und eine Rückmeldung ein.' );
	}
	if ( mb_strlen( $name ) > 40 || mb_strlen( $zweck ) > 100 || mb_strlen( $text ) > 2000 ) {
		return $fehler( 'Ein Text ist zu lang. Erlaubt sind 40 Zeichen beim Nickname, 100 beim Einsatzzweck und 2.000 bei der Rückmeldung.' );
	}
	// Die Internetadresse wird nur als Prüfsumme und höchstens eine Stunde gespeichert.
	$sperre = 'kbb_' . substr( wp_hash( $_SERVER['REMOTE_ADDR'] ?? '' ), 0, 20 );
	$bisher = (int) get_transient( $sperre );
	$offen  = (int) wp_count_posts( KBB_TYP )->pending;
	if ( $bisher >= KBB_JE_STUNDE || $offen >= KBB_OFFEN ) {
		return $fehler( 'Gerade sind zu viele Bewertungen eingegangen. Bitte versuche es später noch einmal.', 429 );
	}
	set_transient( $sperre, $bisher + 1, HOUR_IN_SECONDS );

	$id = wp_insert_post( wp_slash( array(
		'post_type'    => KBB_TYP,
		'post_status'  => 'pending',
		'post_title'   => $modelle[ $modell ] . ', ' . $sterne . ' von 5 Sternen',
		'post_content' => $text,
		'meta_input'   => array( 'kbb_modell' => $modell, 'kbb_sterne' => $sterne, 'kbb_computer' => $computer, 'kbb_name' => $name, 'kbb_zweck' => $zweck ),
	) ), true );
	if ( is_wp_error( $id ) ) {
		return $fehler( 'Die Bewertung konnte nicht gespeichert werden. Bitte versuche es später noch einmal.', 500 );
	}
	if ( $offen < 20 ) { // Bei einer Spamwelle nicht auch noch das Postfach füllen
		wp_mail(
			get_option( 'admin_email' ),
			'Neue Bewertung zu ' . $modelle[ $modell ],
			"$name gibt $sterne von 5 Sternen.\nComputer: $computer\nEinsatzzweck: " . ( $zweck ? $zweck : 'keine Angabe' ) . "\n\n" . $text . "\n\nPrüfen und freigeben: " . admin_url( 'edit.php?post_status=pending&post_type=' . KBB_TYP )
		);
	}
	return new WP_REST_Response( array( 'ok' => true ), 201 );
}

/* Öffentliche Schnittstelle für benchmark.ki-bots.org: Lesen zeigt nur freigegebene Bewertungen. */
add_action( 'rest_api_init', function () {
	register_rest_route( 'kibots/v1', '/bewertungen', array( array(
		'methods'             => 'POST',
		'permission_callback' => '__return_true',
		'callback'            => 'kbb_einreichen',
	), array(
		'methods'             => 'GET',
		'permission_callback' => '__return_true',
		'callback'            => function () {
			$modelle = array();
			foreach ( get_posts( array( 'post_type' => KBB_TYP, 'post_status' => 'publish', 'numberposts' => -1, 'orderby' => 'date', 'order' => 'DESC' ) ) as $p ) {
				$modelle[ $p->kbb_modell ][] = array(
					'sterne'   => (int) $p->kbb_sterne,
					'text'     => wp_specialchars_decode( $p->post_content, ENT_QUOTES ), // WordPress speichert & als &amp;, die Webseite maskiert selbst
					'name'     => $p->kbb_name ? $p->kbb_name : 'Anonym',
					'computer' => $p->kbb_computer,
					'zweck'    => $p->kbb_zweck,
					'datum'    => get_the_date( 'Y-m-d', $p ),
				);
			}
			foreach ( $modelle as $k => $liste ) {
				$modelle[ $k ] = array(
					'anzahl'      => count( $liste ),
					'schnitt'     => count( $liste ) >= KBB_MINDEST ? round( array_sum( array_column( $liste, 'sterne' ) ) / count( $liste ), 1 ) : null,
					'bewertungen' => $liste,
				);
			}
			return array( 'mindestens' => KBB_MINDEST, 'computer' => KBB_COMPUTER, 'modelle' => (object) $modelle );
		},
	) ) );
} );

/* Übersicht im Adminbereich: alles auf einen Blick, Freigabe mit einem Klick. */
add_filter( 'manage_' . KBB_TYP . '_posts_columns', function () {
	return array( 'cb' => '<input type="checkbox">', 'title' => 'Modell und Sterne', 'kbb_text' => 'Rückmeldung', 'kbb_zweck' => 'Einsatzzweck', 'kbb_computer' => 'Computer', 'kbb_name' => 'Nickname', 'date' => 'Datum' );
} );
add_action( 'manage_' . KBB_TYP . '_posts_custom_column', function ( $spalte, $id ) {
	if ( 'kbb_text' === $spalte ) {
		echo nl2br( esc_html( get_post( $id )->post_content ) );
	} elseif ( in_array( $spalte, array( 'kbb_computer', 'kbb_zweck', 'kbb_name' ), true ) ) {
		echo esc_html( get_post_meta( $id, $spalte, true ) );
	}
}, 10, 2 );
add_filter( 'post_row_actions', function ( $aktionen, $p ) {
	if ( KBB_TYP === $p->post_type && 'pending' === $p->post_status && current_user_can( 'publish_post', $p->ID ) ) {
		$url      = wp_nonce_url( admin_url( 'admin-post.php?action=kbb_freigeben&id=' . $p->ID ), 'kbb_freigeben_' . $p->ID );
		$aktionen = array( 'kbb' => '<a href="' . esc_url( $url ) . '"><b>Freigeben</b></a>' ) + $aktionen;
	}
	return $aktionen;
}, 10, 2 );
add_action( 'admin_post_kbb_freigeben', function () {
	$id = (int) ( $_GET['id'] ?? 0 );
	check_admin_referer( 'kbb_freigeben_' . $id );
	if ( KBB_TYP !== get_post_type( $id ) || ! current_user_can( 'publish_post', $id ) ) {
		wp_die( 'Dafür fehlt die Berechtigung.' );
	}
	wp_update_post( array( 'ID' => $id, 'post_status' => 'publish' ) );
	wp_safe_redirect( admin_url( 'edit.php?post_type=' . KBB_TYP ) );
	exit;
} );
add_action( 'admin_menu', function () { // Zahl der offenen Bewertungen am Menüpunkt
	global $menu;
	$offen = (int) wp_count_posts( KBB_TYP )->pending;
	foreach ( $offen ? $menu : array() as $i => $punkt ) {
		if ( 'edit.php?post_type=' . KBB_TYP === $punkt[2] ) {
			$menu[ $i ][0] .= ' <span class="awaiting-mod">' . $offen . '</span>';
		}
	}
}, 99 );
