import 'package:flutter_test/flutter_test.dart';

import 'package:bystander_app/main.dart';
import 'package:bystander_app/screens/bystander_home_screen.dart';

void main() {
  testWidgets('Splash screen transitions to Bystander portal', (WidgetTester tester) async {
    await tester.pumpWidget(const GoldenHourBystanderApp());

    expect(find.text('Enter Emergency Portal →'), findsOneWidget);

    await tester.pump(const Duration(milliseconds: 2700));
    await tester.pump(const Duration(milliseconds: 700));

    expect(find.byType(BystanderHomeScreen), findsOneWidget);
    expect(find.text('Report Emergency'), findsOneWidget);
    expect(find.text('Record Voice Report'), findsOneWidget);
    expect(find.text('Send Text Emergency Report'), findsOneWidget);
  });
}
