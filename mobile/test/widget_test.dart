import 'package:fixora/main.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('Requester can open the sign-in form and sees required fields', (
    tester,
  ) async {
    await tester.pumpWidget(const FixoraApp());
    expect(find.text('Fixora'), findsOneWidget);
    await tester.tap(find.text('Sign in'));
    await tester.pumpAndSettle();
    expect(find.text('This field is required.'), findsNWidgets(2));
  });
}
